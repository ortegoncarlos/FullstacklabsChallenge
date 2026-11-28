"""Resolve discontinued products through their ``replaced_by`` chain."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .models import Product

# Reasons a caller can turn into line flags.
DISCONTINUED_REPLACED = "discontinued_replaced"
DISCONTINUED_NO_REPLACEMENT = "discontinued_no_replacement"
REPLACEMENT_MISSING = "replacement_missing"
REPLACEMENT_CYCLE = "replacement_cycle"
UNKNOWN_PART = "unknown_part"


@dataclass(frozen=True)
class Resolution:
    requested: str
    original: Product | None  # the product that was asked for, if it exists
    product: Product | None  # the active product to quote, if one was found
    chain: tuple[str, ...]  # part numbers visited, requested first
    reason: str | None  # None when the requested part is active

    @property
    def ok(self) -> bool:
        return self.product is not None

    @property
    def replaced(self) -> bool:
        return self.ok and len(self.chain) > 1


def resolve_replacement(part: str, products: Mapping[str, Product]) -> Resolution:
    """Follow ``replaced_by`` from ``part`` to an active product.

    ``products`` maps canonical part number -> Product. Stops on a cycle,
    a missing target or a discontinued product with no replacement, and
    then returns ``product=None`` with the reason so the caller can flag it.
    """
    original = products.get(part)
    chain: list[str] = []
    current: str | None = part

    def result(product: Product | None, reason: str | None) -> Resolution:
        return Resolution(part, original, product, tuple(chain), reason)

    while True:
        if current in chain:
            return result(None, REPLACEMENT_CYCLE)
        found = products.get(current)
        if found is None:
            if not chain:
                return result(None, UNKNOWN_PART)
            chain.append(current)
            return result(None, REPLACEMENT_MISSING)
        chain.append(current)
        if found.is_active:
            return result(found, None if len(chain) == 1 else DISCONTINUED_REPLACED)
        if not found.replaced_by:
            return result(None, DISCONTINUED_NO_REPLACEMENT)
        current = found.replaced_by
