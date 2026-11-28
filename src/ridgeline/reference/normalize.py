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


# --------------------------------------------------------------------------- #
# Descriptions
# --------------------------------------------------------------------------- #

# Only these denominators are treated as fractions, so "230/460V" stays put.
_FRACTION_DENOMINATORS = {2, 4, 8, 16, 32, 64}
_MIXED_FRACTION = re.compile(r"(?<![\d/.])(\d+)[- ](\d+)/(\d+)(?![\d/])")
_SIMPLE_FRACTION = re.compile(r"(?<![\d/.])(\d+)/(\d+)(?![\d/])")
_INCH = re.compile(r"(\d)\s*(?:\"|inch(?:es)?\b|in\b\.?)")
_FOOT = re.compile(r"(\d)\s*(?:'|feet\b|foot\b|ft\b\.?)")
_POUND_MARK = re.compile(r"(\d)\s*#")
_DIMENSION_X = re.compile(r"(\d)\s*x\s*(?=\d)")
_GRADE = re.compile(r"\bgr\.?\s*(\d)")
_GLUED_UNIT = re.compile(r"(\d)(hp|mm|cm|rpm|psi|vac|v|mil|oz|gal|lbs|lb|micron|ph)\b")
_NON_WORD = re.compile(r"[^a-z0-9.\s]")
_STRAY_DOT = re.compile(r"(?<!\d)\.|\.(?!\d)")

_CHAR_REPLACEMENTS = {
    "“": '"', "”": '"', "″": '"', "''": '"',
    "‘": "'", "’": "'", "′": "'",
    "⁄": "/", "°": " deg ",
}
_TOKEN_MAP = {
    "ss": "stainless steel", "sst": "stainless steel",
    "hyd": "hydraulic", "fp": "full port", "gr": "grade",
    "thk": "thick", "galv": "galvanized", "brg": "bearing",
    "elb": "elbow", "ell": "elbow", "degree": "deg",
    "gallon": "gal", "inch": "in", "lbs": "lb", "ph": "phase",
    "cs": "case", "bx": "box", "pk": "pack",
    "small": "s", "medium": "m", "large": "l", "xlarge": "xl",
}
_PLURAL_EXCEPTIONS = {"lens", "series", "chassis"}


def _format_fraction(whole: int, num: int, den: int) -> str | None:
    if den not in _FRACTION_DENOMINATORS:
        return None
    value = whole + num / den
    return f"{value:.4f}".rstrip("0").rstrip(".")


def _replace_mixed(m: re.Match) -> str:
    return _format_fraction(int(m[1]), int(m[2]), int(m[3])) or m[0]


def _replace_simple(m: re.Match) -> str:
    return _format_fraction(0, int(m[1]), int(m[2])) or m[0]


def _singular(token: str) -> str:
    if not token.isalpha() or len(token) <= 3 or token in _PLURAL_EXCEPTIONS:
        return token
    if token.endswith("sses") or token.endswith("xes"):
        return token[:-2]
    if token.endswith("ies"):
        return token[:-3] + "y"
    if token.endswith(("ss", "us", "is")) or not token.endswith("s"):
        return token
    return token[:-1]


def normalize_description(raw: str | None) -> str:
    """Normalize free-text descriptions for fuzzy matching.

    Lowercase; fractions to decimals (``1-1/2"`` -> ``1.5 in``); inch/foot/
    pound marks to ``in``/``ft``/``lb``; ``w/`` -> ``with``; abbreviations
    expanded (``SS`` -> ``stainless steel``, ``FP`` -> ``full port``);
    plurals singularized; punctuation removed. Idempotent.
    """
    text = _clean_text(raw).lower()
    for old, new in _CHAR_REPLACEMENTS.items():
        text = text.replace(old, new)
    text = re.sub(r"\bw/o\b", " without ", text)
    text = re.sub(r"\bw/", " with ", text)
    text = re.sub(r"\bs/s\b", " ss ", text)
    text = _MIXED_FRACTION.sub(_replace_mixed, text)
    text = _SIMPLE_FRACTION.sub(_replace_simple, text)
    text = _INCH.sub(r"\1 in ", text)
    text = _FOOT.sub(r"\1 ft ", text)
    text = _POUND_MARK.sub(r"\1 lb ", text)
    text = _DIMENSION_X.sub(r"\1 x ", text)
    text = _GRADE.sub(r"grade \1", text)
    text = _GLUED_UNIT.sub(r"\1 \2", text)
    text = _NON_WORD.sub(" ", text)
    text = _STRAY_DOT.sub(" ", text)
    tokens = (_TOKEN_MAP.get(t, t) for t in map(_singular, text.split()))
    return " ".join(tokens)


def description_tokens(text: str | None) -> list[str]:
    """Tokens of the normalized description (input may be raw or normalized)."""
    return normalize_description(text).split()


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


# --------------------------------------------------------------------------- #
# Customers
# --------------------------------------------------------------------------- #

_COMPANY_SUFFIXES = {"co", "company", "inc", "incorporated", "llc", "corp", "corporation", "ltd", "lp"}
_EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
# Second-level labels that are not the company name ("foo.co.uk", "mail.foo.com").
_GENERIC_LABELS = {"co", "com", "org", "net", "ac", "gov", "mail", "email", "smtp"}
_MIN_HINT_PREFIX = 6


def normalize_customer_name(raw: str | None) -> str:
    """Lowercase, ``&`` -> ``and``, punctuation removed, legal suffixes dropped."""
    text = _clean_text(raw).lower().replace("&", " and ")
    tokens = re.sub(r"[^a-z0-9]+", " ", text).split()
    while tokens and tokens[-1] in _COMPANY_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


def email_domain(raw: str | None) -> str | None:
    """Lowercased domain of the first email address in ``raw``, if any."""
    match = _EMAIL.search(_clean_text(raw))
    return match.group(1).lower() if match else None


def email_domain_hint(raw: str | None) -> str | None:
    """Company label of an email domain: ``npatel@mail.lakeshorefoods.com`` -> ``lakeshorefoods``."""
    domain = email_domain(raw)
    if not domain:
        return None
    labels = domain.split(".")[:-1]  # drop the TLD
    while len(labels) > 1 and labels[-1] in _GENERIC_LABELS:
        labels.pop()
    labels = [lbl for lbl in labels if lbl not in _GENERIC_LABELS] or labels
    return re.sub(r"[^a-z0-9]", "", labels[-1]) or None


def name_matches_domain_hint(name: str | None, hint: str | None) -> bool:
    """True when an email-domain hint plausibly names this customer.

    Matches the compact name exactly, a prefix of it of at least 6 chars
    (``mesafab`` ~ Mesa Fabrication), or the name's acronym (``tcwd``).
    The result is a hint only; the caller decides what to do with it.
    """
    if not hint:
        return False
    tokens = normalize_customer_name(name).split()
    compact = "".join(tokens)
    acronym = "".join(t[0] for t in tokens)
    if not compact:
        return False
    if hint == compact or (len(tokens) > 1 and hint == acronym):
        return True
    return len(hint) >= _MIN_HINT_PREFIX and compact.startswith(hint)
