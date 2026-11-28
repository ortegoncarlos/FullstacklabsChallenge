"""Remove quantity expressions from raw line text before description scoring.

Only used when matching falls back to ``as_written``: "x 30", "qty 24",
"20 ea" or "- 300" are quantities, not specs, and would otherwise count as
missing spec tokens. Spec numbers ("6205", "#40", "3/8", "5HP",
'1/2-13 x 2"', "20x20x2") are left alone.
"""

from __future__ import annotations

import re

from ridgeline.reference.normalize import normalize_unit

_N = r"\d+(?:\.\d+)?"
# A standalone number: not followed by an inch/foot mark, a fraction, a letter or another number.
_END = r"(?![\w\"'/.\-]|\s*\d)"
_OCR = re.compile(r"\s*\(\s*confidence\s*[\d.]+\s*\)", re.IGNORECASE)
_QTY_WORD = re.compile(rf"\s*[-,]?\s*\bqty\s*[:.]?\s*({_N}){_END}", re.IGNORECASE)
_TIMES = re.compile(rf"\s+[x×]\s*({_N}){_END}", re.IGNORECASE)
_TRAILING_DASH = re.compile(rf"\s+-\s*({_N})\s*$")
_LEADING_UNIT = re.compile(rf"^\s*({_N})\s+([a-z]+)\.?\s+", re.IGNORECASE)
_LEADING_BARE = re.compile(rf"^\s*({_N})\s+(?=[a-z]+\d)", re.IGNORECASE)  # "10 A42 ..."
_TRAILING_UNIT = re.compile(rf"\s*[,-]?\s*({_N})\s+([a-z]+)\.?\s*$", re.IGNORECASE)


def _same(number: str, quantity: float | None) -> bool:
    return quantity is not None and float(number) == float(quantity)


def strip_quantity(text: str, quantity: float | None = None) -> str:
    text = _OCR.sub("", text)
    text = _QTY_WORD.sub("", text)
    # "x 30" anywhere when it is the line quantity; at the very end in any case.
    text = _TIMES.sub(lambda m: "" if _same(m[1], quantity) or m.end() == len(m.string.rstrip()) else m[0], text)
    text = _TRAILING_DASH.sub("", text)
    text = _LEADING_UNIT.sub(lambda m: "" if normalize_unit(m[2]) else m[0], text)
    # "10 A42 v-belts": a bare leading number before a part code, only when it is
    # the line quantity ("3 HP motor" and "6205 bearings" keep their numbers).
    text = _LEADING_BARE.sub(lambda m: "" if _same(m[1], quantity) else m[0], text)
    text = _TRAILING_UNIT.sub(lambda m: "" if normalize_unit(m[2]) else m[0], text)
    return " ".join(text.split())
