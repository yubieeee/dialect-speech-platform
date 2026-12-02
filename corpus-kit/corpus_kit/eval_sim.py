"""粗糙、可批量的听感代理：CAM++ 余弦相似度。

合成音对真实文昌口播的相似度高，只说明音色/口音靠近这批录音。
它不判断字是否读对。同一文本若有真人 wav，另给一条 parallel。

  PYTHONPATH=corpus-kit python -m corpus_kit eval-sim --dialect wenchang
  PYTHONPATH=corpus-kit python -m corpus_kit eval-sim --dialect wenchang --synth evals/ep3
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np

from .paths import ROOT, dialect_root

CAMPPLUS = ROOT / "voice-engine/.runtime/models/Fun-CosyVoice3-0.5B-2512/campplus.onnx"
TOP_K = 5


def _load_16k(path: Path):
    import soundfile as sf
    import torch
    import torchaudio

    audio, sr = sf.read(path, always_2d=True, dtype="float32")
    wav = torch.from_numpy(np.ascontiguousarray(audio.T)).mean(dim=0, keepdim=True)
    if sr != 16000:
        wav = torchaudio.transforms.Resample(orig_freq=sr, new_freq=16000)(wav)
    return wav


def _embed_many(paths: list[Path], onnx: Path) -> np.ndarray:
    import onnxruntime
    import torchaudio.compliance.kaldi as kaldi

    opt = onnxruntime.SessionOptions()
    opt.intra_op_num_threads = 1
    sess = onnxruntime.InferenceSession(
        str(onnx), sess_options=opt, providers=["CPUExecutionProvider"]
    )
    name = sess.get_inputs()[0].name
    vecs = []
    for path in paths:
        wav = _load_16k(path)
        feat = kaldi.fbank(wav, num_mel_bins=80, dither=0, sample_frequency=16000)
        feat = feat - feat.mean(dim=0, keepdim=True)
        if feat.shape[0] > 10 * 100:
            feat = feat[: 10 * 100]
        emb = sess.run(None, {name: feat.unsqueeze(0).numpy()})[0].reshape(-1)
        emb = emb / (np.linalg.norm(emb) + 1e-8)
        vecs.append(emb.astype(np.float32))
    return np.stack(vecs, axis=0)


def _topk_mean(sims: np.ndarray, k: int) -> float:
    if sims.size == 0:
        return float("nan")
    k = min(k, sims.size)
    part = np.partition(sims, -k)[-k:]
    return float(part.mean())


def _wavs(folder: Path) -> list[Path]:
    return sorted(p for p in folder.glob("*.wav") if p.is_file())


def _parallel_index(root: Path) -> dict[str, Path]:
    """text_zh → 真人 wav。同文取第一条。"""
    manifest = root / "manifest.jsonl"
    out: dict[str, Path] = {}
    if not manifest.is_file():
        return out
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        text = str(row.get("text_zh") or "").strip()
        wav = str(row.get("wav") or "")
        if text and wav and text not in out:
            path = root / wav
            if path.is_file():
                out[text] = path
    return out


def evaluate(
    dialect: str,
    *,
    synth_dir: Path | None,
    prompt: Path | None,
) -> dict:
    if not CAMPPLUS.is_file():
        raise FileNotFoundError(CAMPPLUS)
    root = dialect_root(dialect)
    refs = _wavs(root / "wav16k")
    if len(refs) < 2:
        raise FileNotFoundError(f"真人参照不足: {root / 'wav16k'}")
    synths = _wavs(synth_dir) if synth_dir else []
    prompt_paths = [prompt] if prompt and prompt.is_file() else []
    paths = refs + synths + prompt_paths
    embs = _embed_many(paths, CAMPPLUS)
    ref_emb = embs[: len(refs)]
    synth_emb = embs[len(refs) : len(refs) + len(synths)]
    prompt_emb = embs[-1] if prompt_paths else None

    # 真人互相离开自己后的 top-k，当作「像这批文昌录音」的刻度
    calib = []
    for i in range(len(refs)):
        sims = ref_emb @ ref_emb[i]
        sims = np.delete(sims, i)
        calib.append(_topk_mean(sims, TOP_K))
    calib_arr = np.array(calib)
    by_text = _parallel_index(root)
    # 预先嵌入 parallel 目标（已在 ref 里）
    ref_by_path = {p.resolve(): ref_emb[i] for i, p in enumerate(refs)}

    rows = []
    for path, emb in zip(synths, synth_emb):
        dialect_sim = _topk_mean(ref_emb @ emb, TOP_K)
        spk = float(prompt_emb @ emb) if prompt_emb is not None else None
        parallel = None
        parallel_name = ""
        stem = path.stem
        for text, gold in by_text.items():
            if text and text in stem:
                g = ref_by_path.get(gold.resolve())
                if g is not None:
                    parallel = float(g @ emb)
                    parallel_name = gold.name
                break
        rows.append(
            {
                "file": path.name,
                "dialect_sim": round(dialect_sim, 3),
                "spk_sim": None if spk is None else round(spk, 3),
                "parallel_sim": None if parallel is None else round(parallel, 3),
                "parallel_ref": parallel_name,
            }
        )

    report = {
        "dialect": dialect,
        "embed": "campplus",
        "top_k": TOP_K,
        "n_refs": len(refs),
        "n_synth": len(synths),
        "prompt": str(prompt) if prompt_paths else "",
        "calib_mean": round(float(calib_arr.mean()), 3),
        "calib_p10": round(float(np.percentile(calib_arr, 10)), 3),
        "calib_p50": round(float(np.percentile(calib_arr, 50)), 3),
        "rows": rows,
    }
    out = root / "reports" / f"sim_eval_{date.today().isoformat()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_markdown(report), encoding="utf-8")
    report["report"] = str(out)
    return report


def _markdown(report: dict) -> str:
    lines = [
        f"# 相似度听感代理 · {date.today().isoformat()}",
        "",
        "CAM++ 余弦。越高越靠近这批真实文昌口播。不表示字读对了。",
        "",
        f"- 真人参照 {report['n_refs']} 条，互相 top-{report['top_k']} 均值 {report['calib_mean']}（p10 {report['calib_p10']}，p50 {report['calib_p50']}）",
        f"- 合成 {report['n_synth']} 条",
        f"- prompt：{report['prompt'] or '未指定'}",
        "",
        "合成的 `dialect_sim` 低于真人 p10，就不要当成「更像文昌」。",
        "",
    ]
    if report["rows"]:
        lines += [
            "| 文件 | dialect_sim | spk_sim | parallel | 对照真人 |",
            "|------|-------------|---------|----------|----------|",
        ]
        for row in report["rows"]:
            lines.append(
                f"| {row['file']} | {row['dialect_sim']} | {row['spk_sim'] if row['spk_sim'] is not None else ''} | {row['parallel_sim'] if row['parallel_sim'] is not None else ''} | {row['parallel_ref']} |"
            )
    else:
        lines.append("这次没有 `--synth` 目录，只写了真人刻度。合成 wav 放进一个目录后再跑。")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="CAM++ 批量相似度（不替代可懂度）")
    p.add_argument("--dialect", default="wenchang")
    p.add_argument("--synth", type=Path, default=None, help="合成 wav 目录")
    p.add_argument("--prompt", type=Path, default=None, help="本次参考音，算 spk_sim")
    args = p.parse_args(argv)
    report = evaluate(args.dialect, synth_dir=args.synth, prompt=args.prompt)
    print(
        json.dumps(
            {k: report[k] for k in ("report", "n_refs", "n_synth", "calib_mean", "calib_p10", "calib_p50")},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
