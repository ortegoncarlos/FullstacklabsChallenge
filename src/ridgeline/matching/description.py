"""Fuzzy description scoring with a penalty for conflicting spec tokens."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from rapidfuzz import fuzz

from ridgeline.reference.models import Product
from ridgeline.reference.normalize import normalize_description

SPEC_PENALTY = 0.25  # per spec token of the query that the product lacks
_NUMBER = re.compile(r"^\d+(?:\.\d+)?$")
_N = r"\d+(?:\.\d+)?"
_DIMENSIONS = re.compile(rf"\b{_N} x {_N} x {_N}\b")  # three-part sizes only (filters, sheets)
_UNIT_WORDS = {"hp", "in", "ft", "mm", "micron", "v", "vac", "rpm", "psi", "lb", "oz", "gal", "mil", "ton", "phase", "grit", "deg"}
# Letter-only tokens that still name a variant (shield type, glove size).
_SPEC_WORDS = {"zz", "s", "m", "l", "xl"}


@dataclass(frozen=True)
class Candidate:
    product: Product
    score: float  # 0..1 after spec penalty
    bonus: float = 0.0  # tie-break only; never part of the confidence

    @property
    def rank_score(self) -> float:
        return self.score + self.bonus


def spec_tokens(normalized: str) -> set[str]:
    """Number+unit pairs ('5 hp'), bare numbers, codes with digits ('2rs', 'a42') and variant words."""
    tokens = normalized.split()
    specs = set(_DIMENSIONS.findall(normalized))  # '20 x 20 x 2' -> one token, order matters
    specs = {re.sub(r"\s*x\s*", "x", d) for d in specs}
    for i, tok in enumerate(tokens):
        if _NUMBER.match(tok):
            nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
            specs.add(f"{tok} {nxt}" if nxt in _UNIT_WORDS else tok)
        elif any(c.isdigit() for c in tok) or tok in _SPEC_WORDS:
            specs.add(tok)
    return specs


def _satisfied(spec: str, product_specs: set[str], product_numbers: set[str]) -> bool:
    if spec in product_specs:
        return True
    # A bare number in the query matches that number with any unit in the product.
    return _NUMBER.match(spec) is not None and spec in product_numbers


@lru_cache(maxsize=512)
def _product_index(description: str) -> tuple[str, frozenset[str], frozenset[str]]:
    norm = normalize_description(description)
    specs = spec_tokens(norm)
    numbers = {s.split()[0] for s in specs if _NUMBER.match(s.split()[0])}
    return norm, frozenset(specs), frozenset(numbers)


def score(query: str, product: Product) -> float:
    q = normalize_description(query)
    p, p_specs, p_numbers = _product_index(product.description)
    base = fuzz.token_set_ratio(q, p) / 100
    missing = sum(1 for s in spec_tokens(q) if not _satisfied(s, p_specs, p_numbers))
    return max(0.0, base - SPEC_PENALTY * missing)


def rank(query: str, products) -> list[Candidate]:
    """Active products sorted by score, best first (one entry per part number)."""
    seen: dict[str, Candidate] = {}
    for prod in products:
        if prod.is_active and prod.part_number not in seen:
            seen[prod.part_number] = Candidate(prod, score(query, prod))
    return sorted(seen.values(), key=lambda c: c.score, reverse=True)
