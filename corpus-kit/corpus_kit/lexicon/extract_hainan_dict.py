"""从《海南音字典》(梁猷刚) docx OCR 抽取字音草稿 → lexicon/chars_draft.tsv

用法:
  PYTHONPATH=corpus-kit python -m corpus_kit extract-dict --dialect wenchang

策略：只采「同行能判定字头」的 〔海音〕；strict 过滤；繁转简。
"""
from __future__ import annotations

import argparse
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from .phonetic_strict import SYL_RE
from .zh_convert import to_simplified

SUP_MAP = str.maketrans("¹²³⁴⁵⁶⁷⁸⁰", "123456780")
TO_SUP = str.maketrans("12345678", "¹²³⁴⁵⁶⁷⁸")


def to_display(ph: str) -> str:
    """内部校验用 ascii 调号；写出 TSV 时与 common_words 一致用上标。"""
    if ph and ph[-1] in "12345678":
        return ph[:-1] + ph[-1].translate(TO_SUP)
    return ph


def simp(s: str) -> str:
    return to_simplified(s) if s else s

SYL_TOKEN = re.compile(
    r"([A-Za-z](?:\s*[A-Za-z]){0,11})\s*([1-8¹²³⁴⁵⁶⁷⁸⁰])?",
)
WC_READ = re.compile(
    r"文昌读\s*([A-Za-z](?:\s*[A-Za-z]){0,11})\s*([1-8¹²³⁴⁵⁶⁷⁸⁰])?",
)

PY = (
    r"[a-züvA-ZÜĀÁǍÀĒÉĚÈĪÍǏÌŌÓǑÒŪÚǓÙǖǘǚǜāáǎàēéěèīíǐìōóǒòūúǔù]"
)

# 字头在 〔 之前：汉字 (+繁体) + 普拼碎片
HEAD_BEFORE_BRACKET = re.compile(
    rf"([一-龥])(?:\s*[（(]([^）)]{{0,24}})[）)])?\s*{PY}{{1,12}}[^〔]{{0,48}}〔"
)

# 上一行短字头（本行只有拼音+〔〕）
HEAD_ONLY_LINE = re.compile(
    rf"^\s*([一-龥])(?:\s*[（(]([^）)]{{0,24}})[）)])?\s*(?:{PY}{{1,12}})?\s*$"
)

NOISE_HEADS = set(
    "的了是在有和不人页画分又厂文读玄去虫无号义世上部么幺之乎也者而"
    "上下中大小天地日月山水木火金土"
)
# 部首「N画」渗入字头时，同音字往往不是该数字本身
STROKE_BLEED_HEADS = set("一二三四五六七八九十")


def load_docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8", errors="replace")
    text = re.sub(r"</w:p>", "\n", xml)
    text = re.sub(r"<w:br[^/]*/>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return (
        text.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .replace("\u3000", " ")
    )


def norm_syl(letters: str, tone: str | None) -> str | None:
    base = re.sub(r"\s+", "", letters).lower()
    if not re.fullmatch(r"[a-z]{1,12}", base):
        return None
    t = (tone or "").translate(SUP_MAP)
    if not t or t not in "12345678":
        return None
    cand = base + t
    if not SYL_RE.match(cand):
        return None
    return cand


def parse_bracket(body: str) -> tuple[list[str], str, str]:
    body = re.sub(r"\s+", " ", body).strip()
    if not body or not re.search(r"[A-Za-z]", body):
        return [], "", ""

    wc = ""
    m_wc = WC_READ.search(body)
    if m_wc:
        alt = norm_syl(m_wc.group(1), m_wc.group(2))
        if alt:
            wc = alt

    readings: list[str] = []
    tongyin = ""
    pos = 0
    first = True
    while pos < len(body):
        while pos < len(body) and body[pos] in " ,，、;；:：":
            pos += 1
        if pos < len(body) and body[pos] == "(":
            close = body.find(")", pos)
            pos = close + 1 if close >= 0 else pos + 1
            continue
        m = SYL_TOKEN.match(body, pos)
        if not m:
            break
        syl = norm_syl(m.group(1), m.group(2))
        pos = m.end()
        if not syl:
            break
        readings.append(syl)
        if first:
            cm = re.match(r"\s*([一-龥])", body[pos : pos + 8])
            if cm:
                tongyin = cm.group(1)
            first = False
        peek = body[pos : pos + 10]
        if re.match(r"\s*[,，、又]\s*[A-Za-z]", peek) or re.match(
            r"\s*[A-Za-z]", peek
        ):
            continue
        break
    return readings, tongyin, wc


def body_line_range(lines: list[str]) -> tuple[int, int]:
    start = 0
    for b in range(0, len(lines), 500):
        n = sum(
            1
            for ln in lines[b : b + 500]
            if "〔" in ln and re.search(r"[A-Za-z].*[1-8¹²³⁴⁵⁶⁷⁸]", ln)
        )
        if n >= 40:
            start = max(0, b - 100)
            break
    end = len(lines)
    for i, ln in enumerate(lines):
        if i <= start + 1000:
            continue
        if "海南话拼音方案的经验" in ln:
            end = i
            break
    return start, end


def extract_entries(text: str) -> list[dict]:
    lines = text.split("\n")
    start, end = body_line_range(lines)
    chunk = lines[start:end]

    rows: list[dict] = []
    prev_head = ""
    prev_conf = "low"

    for ln in chunk:
        only = HEAD_ONLY_LINE.match(ln)
        if only and only.group(1) not in NOISE_HEADS and "〔" not in ln:
            prev_head = only.group(1)
            prev_conf = "medium"
            continue

        if "〔" not in ln:
            prev_head = ""
            continue

        # 行首字头（字典正文常态）
        line_head_m = re.match(rf"^\s*([一-龥])(?:\s*[（(]([^）)]{{0,24}})[）)])?", ln)
        line_head = (
            line_head_m.group(1)
            if line_head_m and line_head_m.group(1) not in NOISE_HEADS
            else ""
        )

        for bm in re.finditer(r"〔([^〕]{1,100})〕", ln):
            readings, tongyin, wc = parse_bracket(bm.group(1))
            if not readings:
                continue

            prefix = ln[: bm.start()]
            head = ""
            conf = "low"
            local = list(HEAD_BEFORE_BRACKET.finditer(prefix + "〔"))
            if line_head and local and local[-1].group(1) == line_head:
                head = line_head
                conf = "high"
            elif line_head and re.search(
                rf"^\s*{re.escape(line_head)}[^〔]{{0,60}}〔", ln
            ):
                # 行首字后较短距离内出现注音
                head = line_head
                conf = "high"
            elif (
                prev_head
                and not line_head
                and re.match(
                    rf"^\s*{PY}{{1,12}}", ln
                )  # 本行以普拼开头，无新字头
            ):
                head = prev_head
                conf = prev_conf

            if not head:
                continue
            # 过滤「三画」等渗入：数字字头须同音字=本字（否则多半是画数粘连）
            if head in STROKE_BLEED_HEADS and tongyin != head:
                continue

            raw = re.sub(r"\s+", " ", bm.group(1)).strip()[:80]
            for i, ph in enumerate(readings):
                rows.append(
                    {
                        "char": simp(head),
                        "phonetic": to_display(ph),
                        "tongyin": simp(tongyin) if i == 0 else "",
                        "wenchang_alt": to_display(wc) if i == 0 and wc else "",
                        "confidence": conf,
                        "raw": simp(raw),
                    }
                )

        prev_head = ""

    return rows


def dedupe(rows: list[dict]) -> list[dict]:
    rank = {"high": 3, "medium": 2, "low": 1}
    best: dict[tuple[str, str], dict] = {}
    for r in rows:
        key = (r["char"], r["phonetic"])
        prev = best.get(key)
        if prev is None or rank[r["confidence"]] > rank[prev["confidence"]]:
            best[key] = r
        elif prev is not None:
            if r["wenchang_alt"] and not prev["wenchang_alt"]:
                prev["wenchang_alt"] = r["wenchang_alt"]
            if r["tongyin"] and not prev["tongyin"]:
                prev["tongyin"] = r["tongyin"]
    out = list(best.values())
    out.sort(key=lambda x: (x["char"], x["phonetic"]))
    return out


def strict_filter(rows: list[dict]) -> list[dict]:
    """降误绑：超多读字只留自证；medium 无同音字丢掉。"""
    by_char: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_char[r["char"]].append(r)

    kept: list[dict] = []
    for ch, items in by_char.items():
        # medium 无同音字 → 不可信
        items = [
            r
            for r in items
            if not (r["confidence"] == "medium" and not r["tongyin"])
        ]
        if len(items) > 3:
            # 只留同音字=本字，或 high+有同音字
            self_ok = [r for r in items if r["tongyin"] == ch]
            if self_ok:
                items = self_ok
            else:
                items = [
                    r
                    for r in items
                    if r["confidence"] == "high" and r["tongyin"]
                ]
                if len(items) > 3:
                    items = items[:3]
        kept.extend(items)

    kept.sort(key=lambda x: (x["char"], x["phonetic"]))
    return kept


def write_tsv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# 海南音字典 · 单字音草稿（梁猷刚 1988，docx OCR 自动抽取）\n"
        "# status=draft-strict；未母语终校；confidence=high|medium\n"
        "# 同行字头 + 合法带调音节；同字过多读则只留自证条目\n"
        "# phonetic=通行海音；wenchang_alt=凡例「文昌读」异读\n"
        "# 来源：wenchang/book/海南音字典-梁猷刚.docx\n"
        "# 复跑：PYTHONPATH=corpus-kit python -m corpus_kit extract-dict --dialect wenchang\n"
        "id\tchar\tphonetic\ttongyin\twenchang_alt\tconfidence\traw\tsource\n"
    )
    parts = [header]
    for i, r in enumerate(rows, 1):
        parts.append(
            "\t".join(
                [
                    f"hd_{i:05d}",
                    r["char"],
                    r["phonetic"],
                    r["tongyin"],
                    r["wenchang_alt"],
                    r["confidence"],
                    r["raw"].replace("\t", " "),
                    "海南音字典/梁猷刚1988",
                ]
            )
            + "\n"
        )
    path.write_text("".join(parts), encoding="utf-8")


def run(*, docx: Path, out: Path) -> dict:
    if not docx.is_file():
        raise FileNotFoundError(f"找不到 docx: {docx}")
    rows = strict_filter(dedupe(extract_entries(load_docx_text(docx))))
    write_tsv(out, rows)
    by_conf: dict[str, int] = defaultdict(int)
    for r in rows:
        by_conf[r["confidence"]] += 1
    return {
        "out": str(out),
        "rows": len(rows),
        "uniq_char": len({r["char"] for r in rows}),
        "wenchang_alt": sum(1 for r in rows if r["wenchang_alt"]),
        "chars_gt3reads": sum(1 for _, n in Counter(r["char"] for r in rows).items() if n > 3),
        "confidence": dict(by_conf),
    }


def main(argv: list[str] | None = None) -> int:
    from ..paths import dialect_root

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dialect", default="wenchang")
    ap.add_argument("--docx", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    root = dialect_root(args.dialect)
    docx = args.docx or (root / "book" / "海南音字典-梁猷刚.docx")
    out = args.out or (root / "lexicon" / "chars_draft.tsv")
    info = run(docx=docx, out=out)
    print(f"wrote {info['out']}")
    print(
        f"rows={info['rows']} uniq_char={info['uniq_char']} "
        f"wenchang_alt={info['wenchang_alt']} chars_gt3reads={info['chars_gt3reads']}"
    )
    print(f"confidence={info['confidence']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
