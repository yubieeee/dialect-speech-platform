"""繁体 → 简体（OpenCC t2s）。

依赖：conda tts 中 `opencc-python-reimplemented`
  pip install opencc-python-reimplemented

用法:
  PYTHONPATH=corpus-kit python -m corpus_kit zh-convert "海南方言豬樹"
  PYTHONPATH=corpus-kit python -m corpus_kit zh-convert --scan dialect-assets/wenchang/lexicon
  PYTHONPATH=corpus-kit python -m corpus_kit zh-convert --file path.tsv --in-place
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_cc = None


def _get_cc():
    global _cc
    if _cc is None:
        try:
            from opencc import OpenCC
        except ImportError as e:
            raise SystemExit(
                "需要 opencc：conda activate tts && "
                "pip install opencc-python-reimplemented"
            ) from e
        _cc = OpenCC("t2s")
    return _cc


def to_simplified(text: str) -> str:
    """整段繁转简；非中文/IPA 原样保留。"""
    if not text:
        return text
    return _get_cc().convert(text)


def has_traditional(text: str) -> bool:
    if not text or not re.search(r"[\u4e00-\u9fff]", text):
        return False
    return to_simplified(text) != text


def convert_file(path: Path, *, in_place: bool) -> tuple[int, str]:
    raw = path.read_text(encoding="utf-8")
    out = to_simplified(raw)
    lines_changed = sum(
        1 for a, b in zip(raw.splitlines(), out.splitlines()) if a != b
    )
    if in_place and out != raw:
        path.write_text(out, encoding="utf-8")
    return lines_changed, out


def scan_path(path: Path) -> list[tuple[int, str, str]]:
    hits = []
    for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if has_traditional(ln):
            hits.append((i, ln[:80], to_simplified(ln)[:80]))
    return hits


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("text", nargs="?", help="直接转换的字符串")
    ap.add_argument("--file", type=Path, help="转换单个文件")
    ap.add_argument("--dir", type=Path, help="目录批量")
    ap.add_argument("--in-place", action="store_true", help="写回文件")
    ap.add_argument("--scan", type=Path, help="只扫描报告繁体行")
    args = ap.parse_args(argv)

    if args.text:
        print(to_simplified(args.text))
        return 0

    if args.scan:
        root = args.scan
        paths = sorted(root.rglob("*")) if root.is_dir() else [root]
        n = 0
        for p in paths:
            if not p.is_file():
                continue
            if p.suffix.lower() not in {".tsv", ".md", ".jsonl", ".json", ".txt"}:
                continue
            hits = scan_path(p)
            if hits:
                print(f"## {p} ({len(hits)} lines)")
                for i, a, b in hits[:30]:
                    print(f"  L{i}: {a}")
                    print(f"     → {b}")
                n += len(hits)
        print(f"total_trad_lines={n}")
        return 0

    if args.file:
        n, out = convert_file(args.file, in_place=args.in_place)
        print(f"{args.file}: lines_changed≈{n} in_place={args.in_place}")
        if not args.in_place:
            sys.stdout.write(out)
        return 0

    if args.dir:
        exts = {".tsv", ".md", ".jsonl", ".json", ".txt"}
        total = 0
        for p in sorted(args.dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in exts:
                n, _ = convert_file(p, in_place=args.in_place)
                if n:
                    print(f"  {p.relative_to(args.dir)}: ~{n} lines")
                    total += n
        print(f"done changed_lines≈{total} in_place={args.in_place}")
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
