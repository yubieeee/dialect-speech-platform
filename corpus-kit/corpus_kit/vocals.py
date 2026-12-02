"""把 wav16k 里的配乐拆掉，只留人声。

混音备份在 wav16k_mix/（第一次见到该文件时拷贝）。
再次运行默认从备份分离，避免对人声再拆一次。
transcode 会用 raw 覆盖 wav16k；那时加 --refresh，先用新的 wav16k 覆盖备份再分离。
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from .manifest import load_manifest, save_manifest
from .media import audio_stats, sha256_file, transcode_to_wav16k
from .paths import dialect_root, ensure_dialect_dirs


def isolate_vocals(
    dialect: str,
    *,
    device: str = "cpu",
    refresh: bool = False,
    only_names: set[str] | None = None,
) -> dict:
    root = ensure_dialect_dirs(dialect)
    wav_dir = root / "wav16k"
    mix_dir = root / "wav16k_mix"
    mix_dir.mkdir(parents=True, exist_ok=True)
    wavs = sorted(p for p in wav_dir.glob("*.wav") if p.is_file())
    if only_names is not None:
        wavs = [p for p in wavs if p.name in only_names]
    if not wavs:
        raise FileNotFoundError(f"没有 wav: {wav_dir}")

    sources: list[Path] = []
    for wav in wavs:
        mix = mix_dir / wav.name
        if refresh or not mix.is_file():
            shutil.copy2(wav, mix)
        sources.append(mix)

    work = root / "sources/mine_work/demucs"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    cmd = [
        sys.executable,
        "-m",
        "demucs",
        "--two-stems",
        "vocals",
        "-n",
        "htdemucs",
        "-d",
        device,
        "-o",
        str(work),
        *[str(p) for p in sources],
    ]
    subprocess.check_call(cmd)

    done = []
    missing = []
    for mix in sources:
        vocal = work / "htdemucs" / mix.stem / "vocals.wav"
        if not vocal.is_file():
            missing.append(mix.name)
            continue
        dst = wav_dir / mix.name
        transcode_to_wav16k(vocal, dst)
        done.append(mix.name)

    _refresh_manifest_hashes(dialect, set(done))
    report = {
        "dialect": dialect,
        "device": device,
        "model": "htdemucs",
        "separated": len(done),
        "missing": missing,
        "mix_dir": str(mix_dir),
        "wav16k": str(wav_dir),
    }
    out = root / "reports/vocals_isolate.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["report"] = str(out)
    if missing:
        raise RuntimeError(f"未找到人声轨: {missing}")
    return report


def _refresh_manifest_hashes(dialect: str, names: set[str]) -> None:
    path = dialect_root(dialect) / "manifest.jsonl"
    if not path.is_file():
        return
    rows = load_manifest(path)
    root = dialect_root(dialect)
    changed = False
    for row in rows:
        if not row.wav or Path(row.wav).name not in names:
            continue
        wav = root / row.wav
        if not wav.is_file():
            continue
        stats = audio_stats(wav)
        row.duration_sec = stats.get("duration_sec")
        row.sample_rate = stats.get("sample_rate")
        row.channels = stats.get("channels")
        row.sha256 = sha256_file(wav)
        changed = True
    if changed:
        save_manifest(path, rows)
