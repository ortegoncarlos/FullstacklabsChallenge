"""Typed, immutable records for the reference CSVs.

Prices are carried exactly as loaded (``Decimal``) and nothing in this
package computes, adjusts or derives a price.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Product:
    part_number: str
    description: str
    category: str
    unit: str
    list_price: Decimal | None
    status: str
    replaced_by: str | None
    primary_warehouse: str | None

    @property
    def is_active(self) -> bool:
        return self.status == "active"


@dataclass(frozen=True)
class CrossRefRow:
    competitor: str
    competitor_part_number: str
    ridgeline_part_number: str
    notes: str | None
    last_verified: date | None


@dataclass(frozen=True)
class Customer:
    customer_id: str
    name: str
    region: str
    pricing_tier: str


@dataclass(frozen=True)
class DataIssue:
    """A data-quality problem found while loading or indexing."""

    kind: str  # e.g. duplicate_row, conflicting_rows, crossref_ambiguous
    source: str  # file name or index name
    key: str  # the part number / id the issue is about
    detail: str
