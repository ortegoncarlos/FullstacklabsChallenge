"""Pure normalization functions for part numbers, descriptions, units and customers."""

from __future__ import annotations

import re
import unicodedata

# --------------------------------------------------------------------------- #
# Part numbers
# --------------------------------------------------------------------------- #

# Labels people put in front of a part number ("P/N:", "Part #", "Item No.").
# A label is stripped only when a separator follows it, so a real part number
# that happens to start with "PN" is left alone.
_PART_LABEL = re.compile(
    r"""^\s*(?:
        p\s*/\s*n | p\.\s*n\. | pn
      | part\s*(?:no\.?|number|num)?
      | item\s*(?:no\.?|number)?
      | sku
      | cat(?:alog)?\s*(?:no\.?)?
    )\s*(?:[:#]|\s)[\s:#]*""",
    re.IGNORECASE | re.VERBOSE,
)
_NON_ALNUM = re.compile(r"[^A-Z0-9]")
_RIDGELINE = re.compile(r"^(?:RL)?0*(\d{6})$")


def _clean_text(raw: str | None) -> str:
    """NFKC-fold, drop BOM/zero-width chars, collapse whitespace."""
    if raw is None:
        return ""
    text = unicodedata.normalize("NFKC", str(raw))
    text = text.replace("﻿", "").replace("​", "")
    return " ".join(text.split())


def normalize_part_number(raw: str | None) -> str:
    """Comparison key for any part number (Ridgeline or competitor).

    Uppercase, label prefixes removed, and every separator (space, dash,
    dot, slash, underscore, unicode dashes) dropped:
    ``"P/N: apx-bb-6206zz"`` -> ``"APXBB6206ZZ"``. Empty input gives ``""``.
    """
    text = _clean_text(raw)
    text = _PART_LABEL.sub("", text)
    text = text.lstrip("#")
    return _NON_ALNUM.sub("", text.upper())


def ridgeline_key(raw: str | None) -> str | None:
    """Canonical Ridgeline part number (``RL`` + 6 digits) or ``None``.

    Accepts a missing ``RL`` prefix and leading zeros (``"0159429"``).
    Anything that is not Ridgeline-shaped returns ``None``.
    """
    match = _RIDGELINE.match(normalize_part_number(raw))
    return f"RL{match.group(1)}" if match else None


def normalize_description(raw):
    return _clean_text(raw)


def description_tokens(text):
    return []


# --------------------------------------------------------------------------- #
# Units
# --------------------------------------------------------------------------- #

_UNIT_VARIANTS: dict[str, tuple[str, ...]] = {
    "EA": ("ea", "each", "pc", "pcs", "piece", "pieces", "unit", "units"),
    "BX": ("bx", "bxs", "box", "boxes"),
    "CS": ("cs", "case", "cases"),
    "PK": ("pk", "pks", "pack", "packs", "pkg", "pkgs", "package", "packages"),
    "FT": ("ft", "feet", "foot", "lf"),
    "RL": ("rl", "roll", "rolls"),
    "PR": ("pr", "prs", "pair", "pairs"),
}
CANONICAL_UNITS: set[str] = set(_UNIT_VARIANTS)
_UNIT_LOOKUP = {v: unit for unit, variants in _UNIT_VARIANTS.items() for v in variants}


def normalize_unit(raw: str | None) -> str | None:
    """Map a unit of measure to a canonical product unit (EA, BX, CS, ...).

    Unknown units (PAIL, drum, dozen, ...) return ``None``: the caller must
    flag them, never guess.
    """
    key = _clean_text(raw).lower().rstrip(".")
    return _UNIT_LOOKUP.get(key)
