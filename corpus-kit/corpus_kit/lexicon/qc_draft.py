"""抽检并清洗 lexicon 草稿（chars_draft / chars_2800 / oral_888）。

用法:
  PYTHONPATH=corpus-kit python -m corpus_kit qc-lexicon --dialect wenchang

规则（保守）：
  chars_draft  — 与 chars_2800 冲突且非自证 → 剔除；非法字头剔除
  chars_2800   — 非单汉字头剔除
  oral_888     — 音节数与汉字数差 ≥3 标 mismatch，不删句
写出：原 TSV 覆写为清洗后；剔除条目 sidecar；reports/lexicon_qc_*.md
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from .phonetic_strict import SYL_RE, SUP_MAP, phonetic_strict_ok, zh_strict_ok

CJK = re.compile(r"[\u4e00-\u9fff]")
SYL_IN_RAW = re.compile(r"[A-Za-z]+[¹²³⁴⁵⁶⁷⁸1-8]")


def load_tsv(path: Path) -> tuple[list[str], list[str], list[dict]]:
    comments: list[str] = []
    header: list[str] | None = None
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            comments.append(line)
            continue
        if not line.strip():
            continue
        cols = line.split("\t")
        if header is None:
            header = cols
            continue
        rec = {header[i]: (cols[i] if i < len(cols) else "") for i in range(len(header))}
        rows.append(rec)
    if header is None:
        raise ValueError(f"无表头: {path}")
    return comments, header, rows


def write_tsv(path: Path, comments: list[str], header: list[str], rows: list[dict]) -> None:
    parts = [c + "\n" for c in comments]
    parts.append("\t".join(header) + "\n")
    for r in rows:
        parts.append("\t".join(r.get(h, "") for h in header) + "\n")
    path.write_text("".join(parts), encoding="utf-8")


def gold_readings(rows_2800: list[dict]) -> dict[str, set[str]]:
    gold: dict[str, set[str]] = defaultdict(set)
    for r in rows_2800:
        ch = r.get("char") or ""
        ph = r.get("phonetic") or ""
        if ch and ph:
            gold[ch].add(ph)
        raw = r.get("raw") or ""
        for tok in SYL_IN_RAW.findall(raw):
            base = re.sub(r"[¹²³⁴⁵⁶⁷⁸1-8]+$", "", tok).lower()
            tone = tok[len(re.sub(r"[¹²³⁴⁵⁶⁷⁸1-8]+$", "", tok)) :].translate(SUP_MAP)
            cand = base + tone
            if SYL_RE.match(cand):
                from .phonetic_strict import TO_SUP

                gold[ch].add(base + tone.translate(TO_SUP))
    return gold


def qc_chars_draft(rows: list[dict], gold: dict[str, set[str]]) -> tuple[list[dict], list[dict], Counter]:
    kept, dropped = [], []
    reasons: Counter = Counter()
    for r in rows:
        ch = r.get("char") or ""
        ph = r.get("phonetic") or ""
        tongyin = r.get("tongyin") or ""
        why = ""
        if len(CJK.findall(ch)) != 1 or len(ch) != 1:
            why = "bad_head"
        elif not phonetic_strict_ok(ph, max_syl=2):
            why = "bad_phonetic"
        elif ch in gold and ph not in gold[ch] and tongyin != ch:
            why = "conflict_2800"
        if why:
            r = dict(r)
            r["qc_drop"] = why
            dropped.append(r)
            reasons[why] += 1
        else:
            kept.append(r)
    return kept, dropped, reasons


def qc_chars_2800(rows: list[dict]) -> tuple[list[dict], list[dict], Counter]:
    kept, dropped = [], []
    reasons: Counter = Counter()
    for r in rows:
        ch = r.get("char") or ""
        ph = r.get("phonetic") or ""
        why = ""
        if len(CJK.findall(ch)) != 1 or len(ch) != 1:
            why = "bad_head"
        elif not phonetic_strict_ok(ph, max_syl=1):
            why = "bad_phonetic"
        if why:
            r = dict(r)
            r["qc_drop"] = why
            dropped.append(r)
            reasons[why] += 1
        else:
            kept.append(r)
    return kept, dropped, reasons


def qc_oral(rows: list[dict]) -> tuple[list[dict], list[dict], Counter]:
    kept, flagged = [], []
    reasons: Counter = Counter()
    for r in rows:
        zh = r.get("text_zh") or ""
        ph = r.get("phonetic") or ""
        n_cjk = len(CJK.findall(zh))
        n_syl = len(ph.split()) if ph else 0
        rec = dict(r)
        if not zh_strict_ok(zh) or not phonetic_strict_ok(ph):
            rec["qc_drop"] = "invalid"
            flagged.append(rec)
            reasons["invalid"] += 1
            continue
        if abs(n_syl - n_cjk) >= 3:
            rec["qc_flag"] = "len_mismatch"
            reasons["len_mismatch"] += 1
        kept.append(rec)
    return kept, flagged, reasons


def _renumber(rows: list[dict], prefix: str, width: int) -> list[dict]:
    out = []
    for i, r in enumerate(rows, 1):
        rec = dict(r)
        rec["id"] = f"{prefix}{i:0{width}d}"
        out.append(rec)
    return out


def run(root: Path) -> dict:
    lex = root / "lexicon"
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (lex / "qc").mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat().replace("-", "")

    cmt2800, hd2800, rows2800 = load_tsv(lex / "chars_2800_draft.tsv")
    k2800, d2800, r2800 = qc_chars_2800(rows2800)
    k2800 = _renumber(k2800, "c28_", 4)
    write_tsv(lex / "chars_2800_draft.tsv", cmt2800, hd2800, k2800)
    if d2800:
        write_tsv(
            lex / "qc" / "chars_2800_dropped.tsv",
            ["# chars_2800 本次剔除"],
            hd2800 + ["qc_drop"],
            d2800,
        )

    gold = gold_readings(k2800)
    cmt, hd, rows = load_tsv(lex / "chars_draft.tsv")
    k, d, r = qc_chars_draft(rows, gold)
    extra = (
        f"# qc {date.today().isoformat()}：与 chars_2800 冲突且非自证已剔除 "
        f"（{len(d)} 条，sidecar lexicon/qc/chars_draft_dropped.tsv）"
    )
    if extra not in cmt:
        cmt.append(extra)
    k = _renumber(k, "hd_", 5)
    write_tsv(lex / "chars_draft.tsv", cmt, hd, k)
    write_tsv(
        lex / "qc" / "chars_draft_dropped.tsv",
        [f"# chars_draft 剔除 {date.today().isoformat()}"],
        hd + ["qc_drop"],
        d,
    )

    cmt8, hd8, rows8 = load_tsv(lex / "oral_888_draft.tsv")
    k8, inv8, r8 = qc_oral(rows8)
    extra8 = (
        f"# qc {date.today().isoformat()}：invalid 已剔除 {len(inv8)}；"
        f"len_mismatch 仅标记 qc_flag 仍保留"
    )
    if not any(x.startswith(f"# qc {date.today().isoformat()}") for x in cmt8):
        cmt8.append(extra8)
    header8 = hd8 if "qc_flag" in hd8 else hd8 + ["qc_flag"]
    k8 = _renumber(k8, "o8_", 4)
    write_tsv(lex / "oral_888_draft.tsv", cmt8, header8, k8)
    if inv8:
        write_tsv(
            lex / "qc" / "oral_888_dropped.tsv",
            ["# oral_888 非法条目"],
            hd8 + ["qc_drop"],
            inv8,
        )

    # 抽样：冲突剔除里前 12 条 + 保留集每 200 一条
    sample_drop = d[:12]
    sample_keep = k[0:: max(len(k) // 8, 1)][:8]
    md = [
        f"# lexicon 抽检清洗 · {date.today().isoformat()}",
        "",
        "## 计数",
        "",
        f"| 表 | 清洗前 | 保留 | 剔除 | 备注 |",
        f"|----|--------|------|------|------|",
        f"| chars_draft | {len(rows)} | {len(k)} | {len(d)} | {dict(r)} |",
        f"| chars_2800 | {len(rows2800)} | {len(k2800)} | {len(d2800)} | {dict(r2800)} |",
        f"| oral_888 | {len(rows8)} | {len(k8)} | invalid {len(inv8)} | {dict(r8)} |",
        "",
        "## chars_draft 剔除样例（conflict_2800 / bad_*）",
        "",
        "| char | phonetic | tongyin | reason |",
        "|------|----------|---------|--------|",
    ]
    for x in sample_drop:
        md.append(
            f"| {x.get('char','')} | {x.get('phonetic','')} | {x.get('tongyin','')} | {x.get('qc_drop','')} |"
        )
    md += [
        "",
        "## chars_draft 保留抽样",
        "",
        "| char | phonetic | tongyin |",
        "|------|----------|---------|",
    ]
    for x in sample_keep:
        md.append(f"| {x.get('char','')} | {x.get('phonetic','')} | {x.get('tongyin','')} |")
    md += [
        "",
        "## 规则",
        "",
        "- `chars_draft` 与附录一 `chars_2800` 读音不一致、且同音字不是本字 → 视为错绑字头，剔除。",
        "- `oral_888` 音节数与汉字数差 ≥ 3 只打 `qc_flag=len_mismatch`，句子仍留着等人校。",
        "- 未做母语终校；`common_words` / 图截金标未改。",
        "",
    ]
    report_path = reports / f"lexicon_qc_{today}.md"
    report_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    return {
        "chars_draft": {"before": len(rows), "kept": len(k), "dropped": len(d), "reasons": dict(r)},
        "chars_2800": {
            "before": len(rows2800),
            "kept": len(k2800),
            "dropped": len(d2800),
            "reasons": dict(r2800),
        },
        "oral_888": {
            "before": len(rows8),
            "kept": len(k8),
            "invalid": len(inv8),
            "reasons": dict(r8),
        },
        "report": str(report_path),
    }


def main(argv: list[str] | None = None) -> int:
    import json

    from ..paths import dialect_root

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dialect", default="wenchang")
    args = ap.parse_args(argv)
    info = run(dialect_root(args.dialect))
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
