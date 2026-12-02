"""海南拼音严格校验（抽取草稿共用）。"""
from __future__ import annotations

import re

SUP = "¹²³⁴⁵⁶⁷⁸"
TO_SUP = str.maketrans("12345678", SUP)
SUP_MAP = str.maketrans(SUP, "12345678")

INITIALS = "dd|dh|ng|gh|hh|b|p|m|v|d|n|l|g|h|z|s|y"
# 与 phonology/wenchang_ipa.tsv、romanization.md 塞尾对齐；另收口语书 uen/un
FINALS = (
    "iang|iong|uang|uad|uag|iab|iam|iao|iou|iag|iog|"
    "ang|eng|ong|uai|ian|uan|uen|ia|ua|io|ue|ai|oi|ui|ao|ou|iu|un|"
    "am|im|an|in|ur|ab|ib|ad|id|ud|ag|eg|og|om|ob|ah|eh|oh|"
    "a|o|e|i|u"
)
# 严格：必须带调号 1–8
SYL_RE = re.compile(rf"^((?:{INITIALS}))?({FINALS})([1-8])$", re.I)

ZH_OK = re.compile(
    "^[\u4e00-\u9fff·、，。？！；：\"\"''（）()\\-—…/\\s]+$"
)
APPROX_NOISE = re.compile(r"母衣|亏挖|好色|离低|喝以|鲁阿|堵母|寡母")


def normalize_phonetic(raw: str) -> str:
    s = raw.strip()
    s = s.replace("'", "¹").replace("'", "¹").replace("`", "¹")
    s = s.replace(".", " ").replace("?", " ").replace("？", " ")
    s = re.sub(rf"([A-Za-z])\s+([{SUP}1-8])", r"\1\2", s)
    s = re.sub(r"\s+", " ", s)
    parts: list[str] = []
    for tok in s.split(" "):
        if not tok:
            continue
        for m in re.finditer(rf"[A-Za-z]+[{SUP}1-8]?", tok):
            syl = m.group(0)
            base = re.sub(rf"[{SUP}1-8]+$", "", syl).lower()
            tone = syl[len(re.sub(rf"[{SUP}1-8]+$", "", syl)) :].translate(SUP_MAP)
            if not tone or tone not in "12345678":
                continue  # 严格：丢弃无调音节
            cand = base + tone
            if SYL_RE.match(cand):
                parts.append(base + tone.translate(TO_SUP))
    return " ".join(parts)


def phonetic_strict_ok(ph: str, *, max_syl: int = 20) -> bool:
    if not ph:
        return False
    toks = ph.split()
    if not toks or len(toks) > max_syl:
        return False
    return all(SYL_RE.match(t.translate(SUP_MAP)) for t in toks)


def zh_strict_ok(zh: str) -> bool:
    if not zh or not ZH_OK.match(zh):
        return False
    if APPROX_NOISE.search(zh):
        return False
    cjk = len(re.findall(r"[\u4e00-\u9fff]", zh))
    return cjk >= 1
