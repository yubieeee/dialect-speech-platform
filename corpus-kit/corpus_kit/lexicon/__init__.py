"""书摘 / 字音草稿工具（繁转简、拼音校验、字典与口语书抽取）。

数据仍写在 dialect-assets/<dialect>/；本包只放脚本。
"""

from .phonetic_strict import normalize_phonetic, phonetic_strict_ok, zh_strict_ok
from .zh_convert import has_traditional, to_simplified

__all__ = [
    "to_simplified",
    "has_traditional",
    "normalize_phonetic",
    "phonetic_strict_ok",
    "zh_strict_ok",
]
