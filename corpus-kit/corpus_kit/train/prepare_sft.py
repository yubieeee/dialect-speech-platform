"""从 tts_train.jsonl 生成单说话人 CosyVoice3 LLM SFT 目录。

写出 Kaldi 四件套 + instruct、parquet data.list、改过的 yaml 和 run_train.sh。
不启动训练。文本只用汉字 text_zh，不写海南拼音。

  PYTHONPATH=corpus-kit python -m corpus_kit prepare-sft --dialect wenchang
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from ..paths import ROOT, dialect_root

COSY = ROOT / "voice-engine/.runtime/sources/CosyVoice"
UPSTREAM_YAML = COSY / "examples/libritts/cosyvoice3/conf/cosyvoice3.yaml"
PRETRAINED = ROOT / "voice-engine/.runtime/models/Fun-CosyVoice3-0.5B-2512"
MATCHA = COSY / "third_party/Matcha-TTS"
DDP_SHIM = Path(__file__).resolve().parent / "ddp_shim"
DEFAULT_INSTRUCT = "请用海南文昌话表达<|endofprompt|>"


def _load_rows(path: Path, speaker: str) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if speaker and row.get("speaker") != speaker:
            continue
        rows.append(row)
    rows.sort(key=lambda r: str(r.get("id", "")))
    return rows


def _check_token(label: str, value: str) -> None:
    if not value or any(ch.isspace() for ch in value):
        raise ValueError(f"{label} 含空白或为空，Kaldi 清单无法写入: {value!r}")


def _write_split(des: Path, rows: list[dict], dialect_dir: Path, instruct: str) -> None:
    des.mkdir(parents=True, exist_ok=True)
    wav_lines, text_lines, utt2spk, spk2utts = [], [], [], {}
    for row in rows:
        utt = str(row["id"])
        text = str(row.get("text_zh") or "").replace("\n", "").strip()
        rel = str(row["wav"])
        wav = (dialect_dir / rel).resolve()
        spk = str(row["speaker"])
        _check_token("utt", utt)
        _check_token("spk", spk)
        _check_token("wav", str(wav))
        if not text:
            raise ValueError(f"{utt} 缺少 text_zh")
        if not wav.is_file():
            raise FileNotFoundError(wav)
        wav_lines.append(f"{utt} {wav}")
        text_lines.append(f"{utt} {text}")
        utt2spk.append(f"{utt} {spk}")
        spk2utts.setdefault(spk, []).append(utt)
    (des / "wav.scp").write_text("\n".join(wav_lines) + "\n", encoding="utf-8")
    (des / "text").write_text("\n".join(text_lines) + "\n", encoding="utf-8")
    (des / "utt2spk").write_text("\n".join(utt2spk) + "\n", encoding="utf-8")
    spk_lines = [f"{spk} {' '.join(utts)}" for spk, utts in spk2utts.items()]
    (des / "spk2utt").write_text("\n".join(spk_lines) + "\n", encoding="utf-8")
    instruct_lines = [f"{line.split(' ', 1)[0]} {instruct}" for line in text_lines]
    (des / "instruct").write_text("\n".join(instruct_lines) + "\n", encoding="utf-8")


def _patch_yaml(src: str, *, max_epoch: int, log_interval: int, accum_grad: int) -> str:
    needle = "    use_spk_embedding: False # change to True during sft"
    if needle not in src:
        raise RuntimeError("上游 yaml 的 use_spk_embedding 行变了，拒绝盲改")
    src = src.replace(needle, "    use_spk_embedding: True # sft", 1)
    start = src.index("\n# llm flow train conf\n")
    end = src.index("\n# gan train conf\n")
    block = src[start:end]
    repls = {
        "    max_epoch: 200\n": f"    max_epoch: {max_epoch}\n",
        "    accum_grad: 2\n": f"    accum_grad: {accum_grad}\n",
        "    log_interval: 100\n": f"    log_interval: {log_interval}\n",
    }
    for old, new in repls.items():
        if block.count(old) != 1:
            raise RuntimeError(f"train_conf 里找不到唯一片段: {old!r}")
        block = block.replace(old, new, 1)
    return src[:start] + block + src[end:]


def _load_wav_16k(path: Path):
    import soundfile as sf
    import torch
    import torchaudio

    audio, sr = sf.read(path, always_2d=True, dtype="float32")
    wav = torch.from_numpy(audio.T)  # (C, T)
    wav = wav.mean(dim=0, keepdim=True)
    if sr != 16000:
        wav = torchaudio.transforms.Resample(orig_freq=sr, new_freq=16000)(wav)
    return wav


def _extract_offline(split_dir: Path, pretrained: Path) -> None:
    """基座没有 speech_tokenizer_v3.batch.onnx 时，用单条 onnx 预先抽出 token 和说话人向量。

    不用上游 extract_*.py：当前 torchaudio 的 load 依赖未安装的 torchcodec。
    """
    import numpy as np
    import onnxruntime
    import torch
    import torchaudio.compliance.kaldi as kaldi
    import whisper

    utt2wav = {}
    utt2spk = {}
    for line in (split_dir / "wav.scp").read_text(encoding="utf-8").splitlines():
        utt, wav = line.split(" ", 1)
        utt2wav[utt] = wav
    for line in (split_dir / "utt2spk").read_text(encoding="utf-8").splitlines():
        utt, spk = line.split(" ", 1)
        utt2spk[utt] = spk

    opt = onnxruntime.SessionOptions()
    opt.intra_op_num_threads = 1
    camp = onnxruntime.InferenceSession(
        str(pretrained / "campplus.onnx"),
        sess_options=opt,
        providers=["CPUExecutionProvider"],
    )
    tok = onnxruntime.InferenceSession(
        str(pretrained / "speech_tokenizer_v3.onnx"),
        sess_options=opt,
        providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
    )
    utt2embedding: dict[str, list[float]] = {}
    spk_bucket: dict[str, list[list[float]]] = {}
    utt2speech_token: dict[str, list[int]] = {}
    for utt, wav_path in utt2wav.items():
        audio = _load_wav_16k(Path(wav_path))
        feat = kaldi.fbank(audio, num_mel_bins=80, dither=0, sample_frequency=16000)
        feat = feat - feat.mean(dim=0, keepdim=True)
        emb = camp.run(None, {camp.get_inputs()[0].name: feat.unsqueeze(0).numpy()})[0].flatten().tolist()
        utt2embedding[utt] = emb
        spk_bucket.setdefault(utt2spk[utt], []).append(emb)
        if audio.shape[1] / 16000 > 30:
            utt2speech_token[utt] = []
            continue
        mel = whisper.log_mel_spectrogram(audio, n_mels=128)
        token = tok.run(
            None,
            {
                tok.get_inputs()[0].name: mel.detach().cpu().numpy(),
                tok.get_inputs()[1].name: np.array([mel.shape[2]], dtype=np.int32),
            },
        )[0].flatten().tolist()
        utt2speech_token[utt] = token
    spk2embedding = {k: torch.tensor(v).mean(dim=0).tolist() for k, v in spk_bucket.items()}
    torch.save(utt2embedding, split_dir / "utt2embedding.pt")
    torch.save(spk2embedding, split_dir / "spk2embedding.pt")
    torch.save(utt2speech_token, split_dir / "utt2speech_token.pt")
    empty = [u for u, t in utt2speech_token.items() if not t]
    if empty:
        raise RuntimeError(f"speech token 为空: {empty}")


def _run_sh(
    *,
    pretrained: Path,
    config: Path,
    train_list: Path,
    cv_list: Path,
    model_dir: Path,
    tb_dir: Path,
    online_onnx: bool,
) -> str:
    onnx_line = f'  --onnx_path "{pretrained}" \\\n' if online_onnx else ""
    return f"""#!/bin/bash
# prepare-sft 生成。只训 llm，不启动除非你执行本脚本。
# 与 cosy-lab / 现役推理不要抢同一张卡：export CUDA_VISIBLE_DEVICES=空闲卡号
set -euo pipefail
export CUDA_VISIBLE_DEVICES="${{CUDA_VISIBLE_DEVICES:-0}}"
export PYTHONIOENCODING=UTF-8
export PYTHONPATH="{COSY}:{MATCHA}:${{PYTHONPATH:-}}"
# torch_ddp 仍会 import deepspeed；无 CUDA_HOME 时装不上，用占位模块
if ! python -c "import deepspeed" >/dev/null 2>&1; then
  echo "deepspeed 未安装，使用 torch_ddp 占位模块" >&2
  export PYTHONPATH="{DDP_SHIM}:${{PYTHONPATH}}"
fi
cd "{COSY}"
torchrun --nnodes=1 --nproc_per_node=1 \\
    --rdzv_id=1986 --rdzv_backend=c10d --rdzv_endpoint=localhost:1234 \\
  cosyvoice/bin/train.py \\
  --train_engine torch_ddp \\
  --config "{config}" \\
  --train_data "{train_list}" \\
  --cv_data "{cv_list}" \\
  --qwen_pretrain_path "{pretrained}/CosyVoice-BlankEN" \\
{onnx_line}  --model llm \\
  --checkpoint "{pretrained}/llm.pt" \\
  --model_dir "{model_dir}" \\
  --tensorboard_dir "{tb_dir}" \\
  --ddp.dist_backend nccl \\
  --num_workers 1 \\
  --prefetch 100 \\
  --timeout 600 \\
  --pin_memory \\
  --use_amp
"""


def _note(speaker: str, n_train: int, n_dev: int, instruct: str, max_epoch: int) -> str:
    return f"""# {speaker} · LLM SFT 冒烟

由 `python -m corpus_kit prepare-sft` 生成。**本目录在 train/exp/ 下，git 忽略。**

| 项 | 值 |
|----|----|
| 说话人 | {speaker} |
| train / dev | {n_train} / {n_dev}（按 id 排序，末 {n_dev} 条为 dev） |
| 文本 | text_zh 汉字，不含拼音 |
| instruct | `{instruct}` |
| 模块 | 只训 llm |
| max_epoch | {max_epoch}（Cosy 循环为 `range(1, max_epoch)`，实际 epoch 1–{max_epoch - 1}） |
| accum_grad | 1 |

## 开训

```bash
conda activate tts
# 先停掉占同一张卡的 cosy-lab
bash run_train.sh
```

权重在 `exp/llm/torch_ddp/epoch_*_whole.pt`。

## 听感（同一 5 句、同一 seed）

用 `sentences/eval_bank_v0.md` 的 E01–E05，三列对照：

1. 基座 + 旧柜面 ref
2. 基座 + 本说话人参考（未微调）
3. 本次 llm.pt + 本说话人参考，instruct 与上表相同

只认「像文昌 / 可懂」是否优于 1 和 2。没有提升就停，不要加 epoch、不要混入其他说话人。
"""


def prepare(
    *,
    dialect: str,
    speaker: str,
    name: str,
    dev_n: int,
    instruct: str,
    max_epoch: int,
    log_interval: int,
    accum_grad: int,
    skip_parquet: bool,
) -> Path:
    root = dialect_root(dialect)
    src = root / "train/data/tts_train.jsonl"
    if not src.is_file():
        raise FileNotFoundError(src)
    if not UPSTREAM_YAML.is_file():
        raise FileNotFoundError(UPSTREAM_YAML)
    rows = _load_rows(src, speaker)
    if len(rows) <= dev_n:
        raise ValueError(f"{speaker} 只有 {len(rows)} 条，不够留出 dev={dev_n}")
    dev, train = rows[-dev_n:], rows[:-dev_n]
    out = root / "train/exp" / name
    data = out / "data"
    _write_split(data / "train", train, root, instruct)
    _write_split(data / "dev", dev, root, instruct)

    yaml_path = out / "cosyvoice3.sft.yaml"
    yaml_path.write_text(
        _patch_yaml(
            UPSTREAM_YAML.read_text(encoding="utf-8"),
            max_epoch=max_epoch,
            log_interval=log_interval,
            accum_grad=accum_grad,
        ),
        encoding="utf-8",
    )
    batch_onnx = PRETRAINED / "speech_tokenizer_v3.batch.onnx"
    if not batch_onnx.is_file():
        if not (PRETRAINED / "speech_tokenizer_v3.onnx").is_file():
            raise FileNotFoundError(PRETRAINED / "speech_tokenizer_v3.onnx")
        for split in ("train", "dev"):
            _extract_offline(data / split, PRETRAINED)
    if not skip_parquet:
        script = COSY / "tools/make_parquet_list.py"
        for split in ("train", "dev"):
            parquet_dir = data / split / "parquet"
            if parquet_dir.exists():
                shutil.rmtree(parquet_dir)
            parquet_dir.mkdir(parents=True)
            subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--num_utts_per_parquet",
                    "1000",
                    "--num_processes",
                    "1",
                    "--src_dir",
                    str(data / split),
                    "--des_dir",
                    str(parquet_dir),
                ],
                check=True,
            )
            listed = parquet_dir / "data.list"
            if not listed.is_file() or listed.stat().st_size == 0:
                raise RuntimeError(f"parquet data.list 为空: {listed}")
            shutil.copyfile(listed, data / f"{split}.data.list")

    model_dir = out / "exp/llm/torch_ddp"
    tb_dir = out / "tensorboard/llm/torch_ddp"
    sh = out / "run_train.sh"
    sh.write_text(
        _run_sh(
            pretrained=PRETRAINED,
            config=yaml_path.resolve(),
            train_list=(data / "train.data.list").resolve(),
            cv_list=(data / "dev.data.list").resolve(),
            model_dir=model_dir.resolve(),
            tb_dir=tb_dir.resolve(),
            online_onnx=batch_onnx.is_file(),
        ),
        encoding="utf-8",
    )
    sh.chmod(0o755)
    (out / "README.md").write_text(
        _note(speaker, len(train), len(dev), instruct, max_epoch),
        encoding="utf-8",
    )
    summary = {
        "speaker": speaker,
        "train": len(train),
        "dev": len(dev),
        "dev_ids": [r["id"] for r in dev],
        "instruct": instruct,
        "out": str(out),
        "pretrained_exists": PRETRAINED.is_dir(),
        "parquet": not skip_parquet,
        "offline_token": not batch_onnx.is_file(),
    }
    (out / "prepare_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="单说话人 CosyVoice3 LLM SFT 准备（不开训）")
    p.add_argument("--dialect", default="wenchang")
    p.add_argument("--speaker", default="musheng_male")
    p.add_argument("--name", default="wc_musheng_llm")
    p.add_argument("--dev-n", type=int, default=3)
    p.add_argument("--instruct", default=DEFAULT_INSTRUCT)
    p.add_argument("--max-epoch", type=int, default=16, help="Cosy 开区间上界；16 即 epoch 1–15")
    p.add_argument("--log-interval", type=int, default=1)
    p.add_argument("--accum-grad", type=int, default=1)
    p.add_argument("--skip-parquet", action="store_true")
    args = p.parse_args(argv)
    if "<|" not in args.instruct or "endofprompt" not in args.instruct:
        print("ERROR: instruct 需含 <|endofprompt|>", file=sys.stderr)
        return 2
    out = prepare(
        dialect=args.dialect,
        speaker=args.speaker,
        name=args.name,
        dev_n=args.dev_n,
        instruct=args.instruct,
        max_epoch=args.max_epoch,
        log_interval=args.log_interval,
        accum_grad=args.accum_grad,
        skip_parquet=args.skip_parquet,
    )
    print(f"OK {out}")
    if not PRETRAINED.is_dir():
        print(f"WARN 基座目录不存在: {PRETRAINED}", file=sys.stderr)
        return 2
    llm = PRETRAINED / "llm.pt"
    if not llm.is_file():
        print(f"WARN 缺少 {llm}", file=sys.stderr)
        return 2
    print(f"下一步: bash {out / 'run_train.sh'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
