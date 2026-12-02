"""从《海南话普通话英语常用口语对照888句》抽取口语/词条草稿。

产出：
  lexicon/oral_888_draft.tsv
  lexicon/chars_2800_draft.tsv
  sentences/oral_888_draft.jsonl

用法:
  PYTHONPATH=corpus-kit python -m corpus_kit extract-oral --dialect wenchang
"""
from __future__ import annotations

import argparse
import re
import zipfile
from collections import Counter
from pathlib import Path

from .phonetic_strict import (
    SUP,
    normalize_phonetic,
    phonetic_strict_ok,
    zh_strict_ok,
)
from .zh_convert import to_simplified

SECTIONS = {
    "常用语": "phrases",
    "常用单词": "words",
    "一般会话": "dialogue",
    "投资开发": "investment",
    "商务、贸易": "business",
    "行政、办公": "admin",
    "金融、税收": "finance",
    "交通、通信": "transport",
    "购物、置业": "shopping",
    "家居、日用": "home",
    "旅游、娱乐": "travel",
    "就业、谋职": "jobs",
    "涉外、社会事务": "affairs",
    "医疗、卫生": "medical",
    "教育、科技": "education",
    "服务业": "service",
}

def load_docx_lines(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8", errors="replace")
    text = re.sub(r"</w:p>", "\n", xml)
    text = re.sub(r"<w:br[^/]*/>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = (
        text.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .replace("\u3000", " ")
    )
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return [ln for ln in lines if ln]


def phonetic_ok(ph: str) -> bool:
    """严格：每个音节均须合法且带调。"""
    return phonetic_strict_ok(ph, max_syl=20)


def entry_ok(zh: str, ph: str) -> bool:
    if not zh_strict_ok(zh) or not phonetic_ok(ph):
        return False
    cjk = len(re.findall(r"[\u4e00-\u9fff]", zh))
    n = len(ph.split())
    # 短词：音节数不得明显少于字数（防 OCR 吞音节）
    if cjk <= 6:
        if n < cjk or n > cjk * 2 + 1:
            return False
    elif n < max(4, int(cjk * 0.55)) or n > cjk * 2 + 2:
        return False
    return True


def is_phonetic_line(ln: str) -> bool:
    if not re.search(r"[A-Za-z]", ln):
        return False
    cjk = len(re.findall(r"[一-龥]", ln))
    latin = len(re.findall(r"[A-Za-z]", ln))
    if cjk > 3:
        return False
    if cjk and cjk >= latin:
        return False
    # 英文句（Title Case / 空格多）不当拼音
    if re.search(r"\b(The|What|Where|How|Is|Are|We|You|In|For|And|Of)\b", ln):
        return False
    if len(re.findall(r"[A-Z]", ln)) >= 2 and " " in ln and not re.search(
        rf"[1-8{SUP}]", ln
    ):
        return False
    # 海南拼音行几乎总有调号或 OCR 的 '
    if re.search(rf"[1-8{SUP}']", ln):
        return True
    if re.fullmatch(rf"[a-z0-9{SUP}'\s.·]+", ln) and 2 <= latin <= 40:
        return True
    return False


def is_english_line(ln: str) -> bool:
    if re.search(r"[一-龥]", ln):
        return False
    if re.search(rf"[1-8{SUP}]", ln):
        return False
    if not re.search(r"[A-Za-z]{2,}", ln):
        return False
    if re.search(r"\b(The|What|Where|How|Is|Are|We|You|In|For|And|Of|A|An)\b", ln):
        return True
    if " " in ln and re.search(r"[A-Z]", ln):
        return True
    return len(re.findall(r"[A-Za-z]", ln)) >= 4 and ln[0].isupper()


def is_zh_head(ln: str) -> bool:
    """普通话条目：含汉字；排除纯汉字拟音短串（无标点且极短）。"""
    cjk = len(re.findall(r"[一-龥]", ln))
    if cjk < 1:
        return False
    latin = len(re.findall(r"[A-Za-z]", ln))
    if latin > cjk * 2 and re.search(rf"[1-8{SUP}']", ln):
        return False
    if cjk < latin:
        return False
    # 排除明显汉字拟音（如「好色亏挖」「堵母衣」）
    if re.search(r"母衣|亏挖|好色|离低|喝以|鲁阿", ln):
        return False
    return True


def clamp_to_section(lines: list[str], start: int, end: int) -> int:
    """前进指针时不得跨过章节标题。"""
    for k in range(start + 1, end):
        if lines[k] in SECTIONS:
            return k
    return end


def is_approx_line(ln: str) -> bool:
    cjk = len(re.findall(r"[一-龥]", ln))
    if cjk < 1 or cjk > 16:
        return False
    if re.search(rf"[1-8{SUP}]", ln) and len(re.findall(r"[A-Za-z]", ln)) > 3:
        return False
    if re.search(r"[.!?。？！]", ln):
        return False
    return len(ln) <= 30


def clean_zh(ln: str) -> str:
    s = to_simplified(re.sub(r"\s+", "", ln))
    return s


def extract_phrases(lines: list[str]) -> list[dict]:
    start_idxs = [i for i, ln in enumerate(lines) if ln == "常用语"]
    start = start_idxs[-1] if start_idxs else 0
    end = next(i for i, ln in enumerate(lines) if ln == "附录一：")

    cat = "phrases"
    rows: list[dict] = []
    i = start + 1
    while i < end:
        ln = lines[i]
        if ln in SECTIONS:
            cat = SECTIONS[ln]
            i += 1
            continue
        if re.fullmatch(r"\d{1,3}", ln) or re.fullmatch(r"[A-Z]", ln):
            i += 1
            continue
        if re.fullmatch(r"[\d\s]{6,}", ln):
            i += 1
            continue

        # 单行四段：白沙 be⁵sa 波撒 Baisha
        m = re.match(
            rf"^([一-龥·、]{{1,24}})\s+"
            rf"([A-Za-z][A-Za-z0-9{SUP}'\s.]{{0,50}})\s+"
            rf"([一-龥eE姆gGbB]{{1,24}})\s+"
            rf"([A-Za-z][A-Za-z\s',.!?/\-]{{1,100}})$",
            ln,
        )
        if m:
            zh = clean_zh(m.group(1))
            ph = normalize_phonetic(m.group(2))
            if entry_ok(zh, ph):
                rows.append(
                    {
                        "text_zh": zh,
                        "phonetic": ph,
                        "approx": m.group(3).strip(),
                        "text_en": m.group(4).strip(),
                        "category": cat,
                    }
                )
            i += 1
            continue

        if is_zh_head(ln) and i + 1 < end and is_phonetic_line(lines[i + 1]):
            # 下一行若是章节名则不要吞掉
            if lines[i + 1] in SECTIONS:
                i += 1
                continue
            zh = clean_zh(ln)
            ph = normalize_phonetic(lines[i + 1])
            j = i + 2
            approx = ""
            en = ""
            if j < end and lines[j] not in SECTIONS and is_approx_line(lines[j]) and not is_english_line(
                lines[j]
            ):
                approx = lines[j]
                j += 1
            if j < end and lines[j] not in SECTIONS and is_english_line(lines[j]):
                en = lines[j]
                j += 1
            j = clamp_to_section(lines, i, j)
            if entry_ok(zh, ph):
                rows.append(
                    {
                        "text_zh": zh,
                        "phonetic": ph,
                        "approx": approx,
                        "text_en": en,
                        "category": cat,
                    }
                )
            i = j
            continue

        m2 = re.match(
            rf"^([一-龥]{{1,24}})\s+([A-Za-z][A-Za-z0-9{SUP}'\s.]{{1,50}})$",
            ln,
        )
        if m2:
            zh = clean_zh(m2.group(1))
            ph = normalize_phonetic(m2.group(2))
            if entry_ok(zh, ph):
                rows.append(
                    {
                        "text_zh": zh,
                        "phonetic": ph,
                        "approx": "",
                        "text_en": "",
                        "category": cat,
                    }
                )
            i += 1
            continue

        i += 1

    # 去重：同 zh+phonetic 保留带英文者
    best: dict[tuple[str, str], dict] = {}
    for r in rows:
        key = (r["text_zh"], r["phonetic"])
        prev = best.get(key)
        if prev is None or (r["text_en"] and not prev["text_en"]):
            best[key] = r
    out = list(best.values())
    out.sort(key=lambda x: (x["category"], x["text_zh"], x["phonetic"]))
    return out


def extract_chars_2800(lines: list[str]) -> list[dict]:
    """附录一：优先抓「汉 普拼 海拼」同现行。"""
    start = next(i for i, ln in enumerate(lines) if ln == "附录一：")
    end = next(i for i, ln in enumerate(lines) if ln == "附录二：")
    chunk = lines[start:end]

    rows: list[dict] = []
    # 本 běn bun³ 笨 bèn bun⁵
    pat = re.compile(
        rf"([一-龥])\s*"
        rf"([āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüĀÁǍÀa-zA-ZüÜ]+)\s+"
        rf"([A-Za-z]+[{SUP}1-8]?)"
    )
    for ln in chunk:
        for m in pat.finditer(ln):
            ch, putonghua, hai = m.group(1), m.group(2), m.group(3)
            ph = normalize_phonetic(hai)
            if not phonetic_ok(ph):
                continue
            if len(ph.split()) != 1:
                continue
            rows.append(
                {
                    "char": ch,
                    "phonetic": ph,
                    "putonghua": putonghua.lower(),
                    "raw": ln[:80],
                }
            )

    # 去重
    best: dict[tuple[str, str], dict] = {}
    for r in rows:
        key = (r["char"], r["phonetic"])
        best[key] = r
    out = list(best.values())
    out.sort(key=lambda x: (x["char"], x["phonetic"]))
    return out


def write_oral_tsv(path: Path, rows: list[dict]) -> None:
    header = (
        "# 海南话口语对照888句 · 词条/短句草稿（王肃强、李强 编，南海出版公司 1993）\n"
        "# status=draft-strict；每音节须合法带调；未母语终校\n"
        "# 顺序来源：普通话 / 海南拼音 / 汉字拟音 / 英语；拟音列可空\n"
        "# 来源：wenchang/book/海南话普通话英语常用口语对照888句 -- 王肃强,李强编.docx\n"
        "# 复跑：PYTHONPATH=corpus-kit python -m corpus_kit extract-oral --dialect wenchang\n"
        "id\ttext_zh\tphonetic\ttext_en\tcategory\tapprox\tsource\n"
    )
    parts = [header]
    for i, r in enumerate(rows, 1):
        parts.append(
            "\t".join(
                [
                    f"o8_{i:04d}",
                    r["text_zh"],
                    r["phonetic"],
                    r["text_en"].replace("\t", " "),
                    r["category"],
                    r["approx"].replace("\t", " "),
                    "口语对照888句/王肃强李强1993",
                ]
            )
            + "\n"
        )
    path.write_text("".join(parts), encoding="utf-8")


def write_chars_tsv(path: Path, rows: list[dict]) -> None:
    header = (
        "# 海南话2800常用字读音表 · 附录一抽取草稿（口语对照888句）\n"
        "# status=draft-strict；仅保留合法带调单音节；远非 2800 全量\n"
        "# 来源：同书附录一；复跑：python -m corpus_kit extract-oral --dialect wenchang\n"
        "id\tchar\tphonetic\tputonghua\traw\tsource\n"
    )
    parts = [header]
    for i, r in enumerate(rows, 1):
        parts.append(
            "\t".join(
                [
                    f"c28_{i:04d}",
                    r["char"],
                    r["phonetic"],
                    r["putonghua"],
                    r["raw"].replace("\t", " "),
                    "口语对照888句/附录一",
                ]
            )
            + "\n"
        )
    path.write_text("".join(parts), encoding="utf-8")


def write_sentence_jsonl(path: Path, rows: list[dict]) -> None:
    """较长条目另存金标草稿，供评测/采集。"""
    import json

    lines_out = []
    n = 0
    for r in rows:
        zh = r["text_zh"]
        if len(re.findall(r"[一-龥]", zh)) < 4:
            continue
        if r["category"] in {"words"} and len(zh) <= 4:
            continue
        n += 1
        lines_out.append(
            json.dumps(
                {
                    "id": f"o8s_{n:04d}",
                    "text_zh": zh,
                    "phonetic": r["phonetic"],
                    "text_en": r["text_en"],
                    "category": r["category"],
                    "source": "oral_888_draft",
                },
                ensure_ascii=False,
            )
        )
    path.write_text("\n".join(lines_out) + ("\n" if lines_out else ""), encoding="utf-8")


def run(
    *,
    docx: Path,
    out_oral: Path,
    out_chars: Path,
    out_sent: Path,
) -> dict:
    if not docx.is_file():
        raise FileNotFoundError(f"找不到 docx: {docx}")
    lines = load_docx_lines(docx)
    oral = extract_phrases(lines)
    chars = extract_chars_2800(lines)
    write_oral_tsv(out_oral, oral)
    write_chars_tsv(out_chars, chars)
    write_sentence_jsonl(out_sent, oral)
    return {
        "oral_rows": len(oral),
        "with_en": sum(1 for r in oral if r["text_en"]),
        "by_category": dict(Counter(r["category"] for r in oral)),
        "chars_rows": len(chars),
        "chars_uniq": len({r["char"] for r in chars}),
        "out_oral": str(out_oral),
        "out_chars": str(out_chars),
        "out_sent": str(out_sent),
    }


def main(argv: list[str] | None = None) -> int:
    from ..paths import dialect_root

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dialect", default="wenchang")
    ap.add_argument("--docx", type=Path, default=None)
    ap.add_argument("--out-oral", type=Path, default=None)
    ap.add_argument("--out-chars", type=Path, default=None)
    ap.add_argument("--out-sent", type=Path, default=None)
    args = ap.parse_args(argv)
    root = dialect_root(args.dialect)
    book = root / "book"
    docx = args.docx or next(book.glob("*888句*.docx"), None)
    if docx is None:
        raise FileNotFoundError(f"找不到 888句 docx: {book}")
    info = run(
        docx=docx,
        out_oral=args.out_oral or (root / "lexicon" / "oral_888_draft.tsv"),
        out_chars=args.out_chars or (root / "lexicon" / "chars_2800_draft.tsv"),
        out_sent=args.out_sent or (root / "sentences" / "oral_888_draft.jsonl"),
    )
    print(f"wrote {info['out_oral']}")
    print(f"  oral rows={info['oral_rows']} with_en={info['with_en']}")
    print(f"  by_category={info['by_category']}")
    print(
        f"wrote {info['out_chars']} rows={info['chars_rows']} "
        f"uniq_char={info['chars_uniq']}"
    )
    print(f"wrote {info['out_sent']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
