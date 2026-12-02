"""OCR《海南方言》云惟利同音字表（图表九）扫描页。

用法:
  PYTHONPATH=corpus-kit python -m corpus_kit extract-woon --dialect wenchang

产出（工作草稿，不进 lexicon 金标层）：
  reports/woon_ocr/woon_homophones_ocr.tsv
  reports/woon_ocr/woon_notes_draft.tsv
人工代表字仍写 lexicon/woon_homophones_draft.tsv。
PNG 缓存：sources/ocr_work/woon/（gitignore）
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path

def _simp(text: str) -> str:
    try:
        from .zh_convert import to_simplified

        return to_simplified(text)
    except SystemExit:
        return text

TONES_6 = ("44", "33", "21", "11", "51", "42")
INITIALS = (
    "ɓ", "b", "m", "f",
    "t", "ɗ", "d", "n", "l",
    "tɕ", "dz", "ɕ",
    "k", "g", "ŋ",
    "ʔ", "h", "ɦ",
)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
RIME_RE = re.compile(r"^[A-Za-zŋŋ]{1,4}$", re.I)
NOTE_HEAD_RE = re.compile(r"^(\d+)\.\s*(.*)$")
SKIP_TXT = {"海南方言", "海南 方言", "語音", "语 音", "图表九"}


def _center(box) -> tuple[float, float]:
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    return sum(xs) / 4.0, sum(ys) / 4.0


def _render_page(pdf: Path, page: int, out_dir: Path, dpi: int) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    prefix = out_dir / f"p{page:03d}"
    dest = Path(f"{prefix}-{page}.png")
    if dest.is_file() and dest.stat().st_size > 1000:
        return dest
    subprocess.check_call(
        ["pdftoppm", "-f", str(page), "-l", str(page), "-png", "-r", str(dpi), str(pdf), str(prefix)],
    )
    found = sorted(out_dir.glob(f"p{page:03d}*.png"))
    if not found:
        raise FileNotFoundError(f"pdftoppm 未生成 {prefix}*.png")
    return found[0]


def _ocr(png: Path):
    from rapidocr import RapidOCR

    if not hasattr(_ocr, "_eng"):
        _ocr._eng = RapidOCR()
    result = _ocr._eng(str(png))
    items = []
    boxes = result.boxes
    txts = result.txts or ()
    scores = result.scores or ()
    if boxes is None:
        return items
    for box, txt, sc in zip(boxes, txts, scores):
        cx, cy = _center(box)
        items.append({"txt": str(txt).strip(), "score": float(sc), "cx": cx, "cy": cy})
    return items


def _norm_rime(raw: str) -> str:
    s = raw.strip().lower().replace("η", "ŋ").replace("ng", "ŋ")
    # 扫描件常见误识
    s = {"0": "ŋ", "o": "ŋ", "enj": "eŋ", "go": "oŋ"}.get(s, s)
    return s


def _nearest(val: float, anchors: list[float]) -> int:
    return min(range(len(anchors)), key=lambda i: abs(anchors[i] - val))


def parse_six_tone(items: list[dict], pdf_page: int) -> list[dict]:
    tone_hits = {t: [] for t in TONES_6}
    for it in items:
        if it["txt"] in TONES_6:
            tone_hits[it["txt"]].append(it)
    present = [t for t in TONES_6 if tone_hits[t]]
    if len(present) < 4:
        return []
    # 表头那一行：每调取最靠上的
    headers = {t: min(tone_hits[t], key=lambda x: x["cy"]) for t in present}
    header_y = sorted(h["cy"] for h in headers.values())[len(headers) // 2]
    col_x = []
    for t in TONES_6:
        if t in headers:
            col_x.append(headers[t]["cx"])
        elif col_x:
            step = (col_x[-1] - col_x[0]) / max(len(col_x) - 1, 1) if len(col_x) > 1 else 200
            col_x.append(col_x[-1] + step)
        else:
            return []
    left_bound = min(col_x) - 40

    rime = ""
    rime_cands = [
        it
        for it in items
        if it["cy"] < header_y - 8 and RIME_RE.match(it["txt"]) and it["txt"] not in TONES_6
    ]
    if rime_cands:
        rime = _norm_rime(min(rime_cands, key=lambda x: abs(x["cx"] - (sum(col_x) / len(col_x))))["txt"])

    left = [
        it
        for it in items
        if it["cx"] < left_bound and it["cy"] > header_y + 10 and it["txt"] not in SKIP_TXT
        and not it["txt"].isdigit()
    ]
    left.sort(key=lambda x: x["cy"])
    # 过多时按 y 均匀抽 18 档
    if len(left) >= 12:
        ys = [it["cy"] for it in left]
        lo, hi = ys[0], ys[-1]
        row_y = [lo + (hi - lo) * i / 17 for i in range(18)]
    else:
        return []

    rows = []
    book_page = pdf_page - 5
    for it in items:
        if it["cy"] <= header_y + 8:
            continue
        if it["cx"] < left_bound:
            continue
        if it["txt"] in SKIP_TXT or it["txt"] in TONES_6:
            continue
        chars = CJK_RE.findall(it["txt"])
        if not chars:
            continue
        ci = _nearest(it["cx"], col_x)
        ri = _nearest(it["cy"], row_y)
        tone = TONES_6[ci]
        initial = INITIALS[ri]
        raw = _simp(it["txt"])
        for ch in chars:
            ch_s = _simp(ch)
            rows.append(
                {
                    "char": ch_s,
                    "rime": rime,
                    "tone": tone,
                    "initial": initial,
                    "raw_cell": raw.replace("\t", " "),
                    "score": f"{it['score']:.3f}",
                    "book_page": str(book_page),
                    "pdf_page": str(pdf_page),
                    "layout": "six-tone",
                }
            )
    return rows


def parse_entering(items: list[dict], pdf_page: int) -> list[dict]:
    """入声页：三韵 × 51/42。"""
    t51 = [it for it in items if it["txt"] == "51"]
    t42 = [it for it in items if it["txt"] == "42"]
    if len(t51) + len(t42) < 4:
        return []
    headers = sorted(t51 + t42, key=lambda x: x["cx"])[:6]
    if len(headers) < 4:
        return []
    header_y = sorted(h["cy"] for h in headers)[len(headers) // 2]
    col_x = [h["cx"] for h in headers]
    while len(col_x) < 6:
        col_x.append(col_x[-1] + 180)
    left_bound = min(col_x) - 40
    rime_cands = [
        it
        for it in items
        if it["cy"] < header_y - 5 and RIME_RE.match(it["txt"]) and it["txt"] not in TONES_6
    ]
    rime_cands.sort(key=lambda x: x["cx"])
    rimes = [_norm_rime(it["txt"]) for it in rime_cands[:3]]
    while len(rimes) < 3:
        rimes.append("")

    left = [
        it
        for it in items
        if it["cx"] < left_bound and it["cy"] > header_y + 10 and not it["txt"].isdigit()
    ]
    left.sort(key=lambda x: x["cy"])
    if len(left) < 10:
        return []
    ys = [it["cy"] for it in left]
    row_y = [ys[0] + (ys[-1] - ys[0]) * i / 17 for i in range(18)]

    rows = []
    book_page = pdf_page - 5
    for it in items:
        if it["cy"] <= header_y + 8 or it["cx"] < left_bound:
            continue
        if it["txt"] in SKIP_TXT or it["txt"] in {"51", "42"}:
            continue
        chars = CJK_RE.findall(it["txt"])
        if not chars:
            continue
        ci = _nearest(it["cx"], col_x)
        ri = _nearest(it["cy"], row_y)
        rime = rimes[min(ci // 2, 2)]
        tone = "51" if ci % 2 == 0 else "42"
        raw = _simp(it["txt"])
        for ch in chars:
            rows.append(
                {
                    "char": _simp(ch),
                    "rime": rime,
                    "tone": tone,
                    "initial": INITIALS[ri],
                    "raw_cell": raw.replace("\t", " "),
                    "score": f"{it['score']:.3f}",
                    "book_page": str(book_page),
                    "pdf_page": str(pdf_page),
                    "layout": "entering",
                }
            )
    return rows


def parse_notes(items: list[dict], pdf_page: int) -> list[dict]:
    ordered = sorted(items, key=lambda x: (round(x["cy"] / 18), x["cx"]))
    text = ""
    for it in ordered:
        t = it["txt"]
        if t in SKIP_TXT or t.isdigit():
            continue
        text += t if t.startswith(tuple("0123456789")) else (" " + t)
    text = re.sub(r"\s+", " ", text)
    chunks = re.split(r"(?=\d{1,3}\.\s)", text)
    out = []
    for ch in chunks:
        m = NOTE_HEAD_RE.match(ch.strip())
        if not m:
            continue
        body = _simp(m.group(2).strip())
        if len(body) < 2:
            continue
        out.append(
            {
                "note_id": m.group(1),
                "text": body,
                "book_page": str(pdf_page - 5),
                "pdf_page": str(pdf_page),
            }
        )
    return out


def write_homophones(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# 《海南方言》云惟利 1987 · 同音字表 OCR 草稿（图表九）\n"
        "# status=ocr-draft；RapidOCR + 格子对齐；声母按表左栏 18 行模板；未母语终校\n"
        "# 六调 44/33/21/11/51/42（勿直接写成海南拼音 1–8）；□/训读未解析\n"
        "# 人工代表字：lexicon/woon_homophones_draft.tsv；本文件在 reports/woon_ocr/\n"
        "# 复跑：PYTHONPATH=corpus-kit python -m corpus_kit extract-woon --dialect wenchang\n"
        "id\tchar\trime\ttone\tinitial\traw_cell\tscore\tbook_page\tpdf_page\tlayout\tsource\n"
    )
    parts = [header]
    seen: set[tuple] = set()
    n = 0
    for r in rows:
        key = (r["char"], r["rime"], r["tone"], r["initial"], r["book_page"])
        if key in seen:
            continue
        seen.add(key)
        n += 1
        parts.append(
            "\t".join(
                [
                    f"wo_{n:05d}",
                    r["char"],
                    r["rime"],
                    r["tone"],
                    r["initial"],
                    r["raw_cell"],
                    r["score"],
                    r["book_page"],
                    r["pdf_page"],
                    r["layout"],
                    "海南方言/云惟利1987/图表九/ocr",
                ]
            )
            + "\n"
        )
    path.write_text("".join(parts), encoding="utf-8")


def write_notes(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# 《海南方言》同音字表 · 缺字简注 OCR 草稿\n"
        "# status=ocr-draft；对应表中 □n\n"
        "id\tnote_id\ttext\tbook_page\tpdf_page\tsource\n"
    )
    parts = [header]
    for i, r in enumerate(rows, 1):
        parts.append(
            "\t".join(
                [
                    f"wn_{i:04d}",
                    r["note_id"],
                    r["text"].replace("\t", " "),
                    r["book_page"],
                    r["pdf_page"],
                    "海南方言/云惟利1987/缺字简注/ocr",
                ]
            )
            + "\n"
        )
    path.write_text("".join(parts), encoding="utf-8")


def run(
    *,
    pdf: Path,
    out_dir: Path,
    cache: Path,
    pdf_start: int,
    pdf_end: int,
    dpi: int,
) -> dict:
    from shutil import which

    if which("pdftoppm") is None:
        raise RuntimeError("需要 poppler 的 pdftoppm")
    if not pdf.is_file():
        raise FileNotFoundError(f"找不到 PDF: {pdf}")

    hom: list[dict] = []
    notes: list[dict] = []
    kinds: dict[str, int] = defaultdict(int)
    for page in range(pdf_start, pdf_end + 1):
        png = _render_page(pdf, page, cache, dpi)
        items = _ocr(png)
        txts = [it["txt"] for it in items]
        joined = "".join(txts)
        if any(k in joined for k in ("缺字", "簡註", "简注")) or (
            sum(1 for t in txts if re.match(r"^\d{1,3}\.", t)) >= 4
        ):
            n = parse_notes(items, page)
            notes.extend(n)
            kinds["notes"] += 1
            continue
        has44 = any(t == "44" for t in txts)
        n51 = sum(1 for t in txts if t == "51")
        if has44:
            rows = parse_six_tone(items, page)
            hom.extend(rows)
            kinds["six-tone"] += 1
        elif n51 >= 2:
            rows = parse_entering(items, page)
            hom.extend(rows)
            kinds["entering"] += 1
        else:
            kinds["skip"] += 1

    out_h = out_dir / "woon_homophones_ocr.tsv"
    out_n = out_dir / "woon_notes_draft.tsv"
    write_homophones(out_h, hom)
    write_notes(out_n, notes)
    summary = {
        "pdf": str(pdf),
        "pages": f"{pdf_start}-{pdf_end}",
        "kinds": dict(kinds),
        "homophone_rows": len(hom),
        "uniq_char": len({r["char"] for r in hom}),
        "rimes": sorted({r["rime"] for r in hom if r["rime"]}),
        "notes": len(notes),
        "out_homophones": str(out_h),
        "out_notes": str(out_n),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    from ..paths import dialect_root, reports_dir

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dialect", default="wenchang")
    ap.add_argument("--pdf", type=Path, default=None)
    ap.add_argument("--pdf-start", type=int, default=119)
    ap.add_argument("--pdf-end", type=int, default=167)
    ap.add_argument("--dpi", type=int, default=130)
    args = ap.parse_args(argv)
    root = dialect_root(args.dialect)
    reports_dir(args.dialect).mkdir(parents=True, exist_ok=True)
    pdf = args.pdf or (root / "book" / "海南方言-云惟利.pdf")
    info = run(
        pdf=pdf,
        out_dir=reports_dir(args.dialect) / "woon_ocr",
        cache=root / "sources" / "ocr_work" / "woon",
        pdf_start=args.pdf_start,
        pdf_end=args.pdf_end,
        dpi=args.dpi,
    )
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
