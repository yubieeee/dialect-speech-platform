"""只读审查 dialect-assets/<dialect>/（可复跑，默认不改数据）。

用法:
  PYTHONPATH=corpus-kit python -m corpus_kit qc-assets --dialect wenchang

覆盖：lexicon TSV、sentences jsonl、gold↔tsv 对齐、manifest 波形、
云惟利 OCR 是否误放进 lexicon、方案外声母 f。

会写 reports/assets_review_YYYYMMDD.md；--stdout-only 则只打印 JSON。
清洗草稿仍用 qc-lexicon（会改 chars_draft 等）。
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from .phonetic_strict import SYL_RE, SUP_MAP, phonetic_strict_ok
from .qc_draft import load_tsv
from .zh_convert import has_traditional

CJK = re.compile(r"^[\u4e00-\u9fff]$")
# 海南拼音层（过 phonetic_strict）；其余为 IPA/台账，只查位置
PINYIN_TSV = {
    "chars_draft.tsv",
    "chars_2800_draft.tsv",
    "oral_888_draft.tsv",
    "common_words.tsv",
    "musheng_letter.tsv",
    "shui_diao_ge_tou.tsv",
    "little_prince_rose.tsv",
    "qiannian_guyantian.tsv",
    "wuzhi_shange.tsv",
    "zhongqiu_bing.tsv",
    "geguo_guoge.tsv",
    "jiujiu_bujian.tsv",
    "raoshe_shunkouliu.tsv",
}
IPA_TSV = {
    "woon_examples_draft.tsv",
    "woon_homophones_draft.tsv",
}
OCR_FORBIDDEN_IN_LEXICON = {
    "woon_homophones_ocr.tsv",
    "woon_notes_draft.tsv",
}
GOLD_TSV_PAIRS = [
    ("musheng_letter_gold.jsonl", "musheng_letter.tsv"),
    ("shui_diao_ge_tou_gold.jsonl", "shui_diao_ge_tou.tsv"),
    ("little_prince_rose_gold.jsonl", "little_prince_rose.tsv"),
    ("qiannian_guyantian_gold.jsonl", "qiannian_guyantian.tsv"),
    ("wuzhi_shange_gold.jsonl", "wuzhi_shange.tsv"),
    ("zhongqiu_bing_gold.jsonl", "zhongqiu_bing.tsv"),
    ("geguo_guoge_gold.jsonl", "geguo_guoge.tsv"),
    ("jiujiu_bujian_gold.jsonl", "jiujiu_bujian.tsv"),
    ("raoshe_shunkouliu_gold.jsonl", "raoshe_shunkouliu.tsv"),
]


def _norm_ph(ph: str) -> str:
    ph = ph.replace("……", " ").replace("…", " ").replace(",", " ")
    return re.sub(r"\s+", " ", ph).strip()


def _failing_syls(ph: str) -> list[str]:
    out = []
    for tok in _norm_ph(ph).split():
        if not SYL_RE.match(tok.translate(SUP_MAP)):
            out.append(tok)
    return out


def _scan_pinyin_tsv(path: Path, *, max_syl: int) -> dict:
    comments, header, rows = load_tsv(path)
    zh_key = "char" if "char" in header else ("text_zh" if "text_zh" in header else None)
    ph_key = "phonetic" if "phonetic" in header else None
    trad = 0
    bad_ph: list[dict] = []
    scheme_f: list[dict] = []
    weird_char = 0
    for r in rows:
        zh = r.get(zh_key, "") if zh_key else ""
        ph = r.get(ph_key, "") if ph_key else ""
        if zh and has_traditional(zh):
            trad += 1
        if zh_key == "char" and zh and not CJK.match(zh):
            weird_char += 1
        if ph:
            if any(re.match(r"^f[aeiou]", t.translate(SUP_MAP), re.I) for t in _norm_ph(ph).split()):
                scheme_f.append({"id": r.get("id", ""), "zh": zh, "phonetic": ph})
            if not phonetic_strict_ok(_norm_ph(ph), max_syl=max_syl):
                bad_ph.append(
                    {
                        "id": r.get("id") or r.get("gold_id", ""),
                        "zh": zh[:24],
                        "phonetic": ph[:80],
                        "syl": _failing_syls(ph),
                    }
                )
    return {
        "file": path.name,
        "n": len(rows),
        "trad": trad,
        "weird_char": weird_char,
        "bad_ph": len(bad_ph),
        "scheme_f": len(scheme_f),
        "bad_ph_samples": bad_ph[:8],
        "scheme_f_samples": scheme_f[:8],
        "comments": comments[:4],
    }


def _scan_jsonl(path: Path, *, max_syl: int) -> dict:
    rows = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            rows.append(json.loads(ln))
    trad = 0
    bad_ph: list[dict] = []
    punct = 0
    for r in rows:
        zh = str(r.get("text_zh") or r.get("text") or "")
        ph = str(r.get("phonetic") or "")
        if has_traditional(zh):
            trad += 1
        if "," in ph or "…" in ph:
            punct += 1
        if ph and not phonetic_strict_ok(_norm_ph(ph), max_syl=max_syl):
            bad_ph.append({"id": r.get("id", ""), "zh": zh[:24], "phonetic": ph[:80], "syl": _failing_syls(ph)})
        elif path.name.endswith("_gold.jsonl") and not ph:
            bad_ph.append({"id": r.get("id", ""), "zh": zh[:24], "phonetic": "<empty>", "syl": []})
    return {
        "file": path.name,
        "n": len(rows),
        "trad": trad,
        "punct_in_ph": punct,
        "bad_ph": len(bad_ph),
        "bad_ph_samples": bad_ph[:8],
    }


def _gold_tsv_align(root: Path) -> list[dict]:
    out = []
    for sj, lj in GOLD_TSV_PAIRS:
        sp, lp = root / "sentences" / sj, root / "lexicon" / lj
        if not sp.is_file() or not lp.is_file():
            out.append({"gold": sj, "tsv": lj, "missing": True})
            continue
        srows = [json.loads(l) for l in sp.read_text(encoding="utf-8").splitlines() if l.strip()]
        _, _, lrows = load_tsv(lp)
        sm = {r.get("id"): r for r in srows}
        mismatch = 0
        samples = []
        for r in lrows:
            gid = r.get("gold_id")
            if gid in sm and _norm_ph(sm[gid].get("phonetic") or "") != _norm_ph(r.get("phonetic") or ""):
                mismatch += 1
                if len(samples) < 3:
                    samples.append(gid)
        out.append(
            {
                "gold": sj,
                "tsv": lj,
                "gold_n": len(srows),
                "tsv_n": len(lrows),
                "ph_mismatch": mismatch,
                "samples": samples,
            }
        )
    return out


def _manifest(root: Path) -> dict:
    man_path = root / "manifest.jsonl"
    if not man_path.is_file():
        return {"n": 0, "missing": True}
    rows = [json.loads(ln) for ln in man_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    ids = [r.get("id") for r in rows]
    man_wav: set[str] = set()
    wav_missing = []
    for r in rows:
        w = r.get("wav") or r.get("wav16k") or ""
        if not w:
            continue
        man_wav.add(Path(w).name)
        if not (root / w).exists():
            wav_missing.append(w)
    disk = {p.name for p in (root / "wav16k").glob("*.wav")} if (root / "wav16k").is_dir() else set()
    return {
        "n": len(rows),
        "dup_ids": len(ids) - len(set(ids)),
        "wav_missing": wav_missing,
        "wav_extra": sorted(disk - man_wav)[:20],
        "wav_disk": len(disk),
    }


def _ocr_placement(root: Path) -> dict:
    lex_hits = [p.name for p in (root / "lexicon").glob("*.tsv") if p.name in OCR_FORBIDDEN_IN_LEXICON]
    reports = root / "reports" / "woon_ocr"
    in_reports = sorted(p.name for p in reports.glob("*.tsv")) if reports.is_dir() else []
    return {
        "forbidden_in_lexicon": lex_hits,
        "reports_woon_ocr": in_reports,
        "ok": not lex_hits,
    }


def run(root: Path) -> dict:
    lex = root / "lexicon"
    sent = root / "sentences"
    tables = []
    if lex.is_dir():
        for p in sorted(lex.glob("*.tsv")):
            if p.name in OCR_FORBIDDEN_IN_LEXICON:
                tables.append({"file": p.name, "error": "ocr_dump_in_lexicon"})
                continue
            if p.name in IPA_TSV:
                _, _, rows = load_tsv(p)
                trad = sum(1 for r in rows if has_traditional(r.get("char") or r.get("text_zh") or ""))
                tables.append({"file": p.name, "n": len(rows), "kind": "ipa", "trad": trad})
                continue
            if p.name in PINYIN_TSV:
                if p.name.startswith("chars"):
                    max_syl = 2
                elif p.name in {"common_words.tsv"}:
                    max_syl = 8
                else:
                    max_syl = 40
                tables.append({**_scan_pinyin_tsv(p, max_syl=max_syl), "kind": "pinyin"})
                continue
            _, _, rows = load_tsv(p)
            tables.append({"file": p.name, "n": len(rows), "kind": "other"})
    golds = []
    if sent.is_dir():
        for p in sorted(sent.glob("*.jsonl")):
            golds.append(_scan_jsonl(p, max_syl=40))
    return {
        "root": str(root),
        "lexicon": tables,
        "sentences": golds,
        "gold_tsv": _gold_tsv_align(root),
        "manifest": _manifest(root),
        "ocr_placement": _ocr_placement(root),
    }


def render_md(info: dict) -> str:
    today = date.today().isoformat()
    lines = [
        f"# dialect-assets 审查 · {today}",
        "",
        "由 `python -m corpus_kit qc-assets` 生成（只读）。清洗草稿用 `qc-lexicon`。",
        "",
        "## lexicon",
        "",
        "| 文件 | 条数 | 类 | bad_ph | 方案外 f | 繁体 |",
        "|------|------|----|--------|----------|------|",
    ]
    for t in info["lexicon"]:
        if t.get("error"):
            lines.append(f"| {t['file']} | — | **{t['error']}** | | | |")
            continue
        lines.append(
            f"| {t.get('file')} | {t.get('n','')} | {t.get('kind','')} | "
            f"{t.get('bad_ph','')} | {t.get('scheme_f','')} | {t.get('trad','')} |"
        )
    lines += ["", "## sentences", "", "| 文件 | 条数 | bad_ph | phonetic 含逗号 | 繁体 |", "|------|------|--------|-----------------|------|"]
    for t in info["sentences"]:
        lines.append(
            f"| {t['file']} | {t['n']} | {t['bad_ph']} | {t.get('punct_in_ph',0)} | {t['trad']} |"
        )
    lines += ["", "## gold ↔ lexicon tsv", "", "| gold | tsv | n | 拼音不一致 |", "|------|-----|---|------------|"]
    for t in info["gold_tsv"]:
        if t.get("missing"):
            lines.append(f"| {t['gold']} | {t['tsv']} | 缺文件 | |")
        else:
            lines.append(f"| {t['gold']} | {t['tsv']} | {t['gold_n']}/{t['tsv_n']} | {t['ph_mismatch']} |")
    man = info["manifest"]
    ocr = info["ocr_placement"]
    lines += [
        "",
        "## manifest / OCR 位置",
        "",
        f"- manifest {man.get('n')} 条；缺 wav {len(man.get('wav_missing') or [])}；"
        f"清单外 wav {man.get('wav_extra')}",
        f"- 云惟利 OCR 在 lexicon：{ocr.get('forbidden_in_lexicon') or '无'}；"
        f"reports/woon_ocr：{ocr.get('reports_woon_ocr') or '无'}",
        "",
        "## 约定",
        "",
        "- lexicon 不放全表 OCR；工作稿只在 `reports/woon_ocr/`",
        "- `common_words` 的 `f-` 按图截保留，记 scheme_f，不当非法音节去删",
        "- 长句 / 短文 tsv 用 max_syl=40；common_words 用 8；单字表用 2",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from ..paths import dialect_root, reports_dir

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dialect", default="wenchang")
    ap.add_argument("--stdout-only", action="store_true", help="不写 reports/ 只打印 JSON")
    args = ap.parse_args(argv)
    root = dialect_root(args.dialect)
    info = run(root)
    md = render_md(info)
    report_path = ""
    if not args.stdout_only:
        rdir = reports_dir(args.dialect)
        rdir.mkdir(parents=True, exist_ok=True)
        report_path = rdir / f"assets_review_{date.today().isoformat().replace('-', '')}.md"
        report_path.write_text(md, encoding="utf-8")
        info["report"] = str(report_path)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if report_path:
        print(f"wrote {report_path}", flush=True)
    ocr_bad = not info["ocr_placement"]["ok"]
    # fail if OCR in lexicon, gold mismatch, missing wav, or pinyin errors besides scheme_f
    fail = ocr_bad or bool(info["manifest"].get("wav_missing"))
    for t in info["lexicon"]:
        if t.get("error"):
            fail = True
        if t.get("kind") == "pinyin" and (t.get("bad_ph") or 0) > (t.get("scheme_f") or 0):
            fail = True
    for t in info["sentences"]:
        if t.get("bad_ph"):
            fail = True
    for t in info["gold_tsv"]:
        if t.get("ph_mismatch"):
            fail = True
    return 2 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
