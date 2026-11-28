"""CSV loaders for products, cross-reference and customers.

Every loader returns ``(records, issues)``. Loaders are tolerant of BOMs,
stray whitespace, blank lines and empty cells. Exact duplicate rows are
collapsed and reported; rows that share a key but disagree are all kept
and reported as ``conflicting_rows`` so nothing is silently picked.
"""

from __future__ import annotations

import csv
from collections.abc import Callable, Hashable, Iterable
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TypeVar

from .models import CrossRefRow, Customer, DataIssue, Product
from .normalize import CANONICAL_UNITS, clean_text, normalize_part_number, normalize_unit, ridgeline_key

T = TypeVar("T")
Loaded = tuple[tuple[T, ...], tuple[DataIssue, ...]]

PRODUCT_COLUMNS = ("part_number", "description", "category", "unit", "list_price", "status", "replaced_by", "primary_warehouse")
CROSS_REFERENCE_COLUMNS = ("competitor", "competitor_part_number", "ridgeline_part_number", "notes", "last_verified")
CUSTOMER_COLUMNS = ("customer_id", "name", "region", "pricing_tier")


def canonical_part(raw: str | None) -> str | None:
    """Ridgeline-shaped numbers become ``RLnnnnnn``; others are kept, uppercased."""
    text = clean_text(raw)
    if not text:
        return None
    return ridgeline_key(text) or text.upper()


def _read_rows(path: Path, columns: Iterable[str]) -> list[tuple[int, dict[str, str | None]]]:
    """Rows as dicts of cleaned values (empty cell -> None), with line numbers."""
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = [clean_text(h).lower() for h in next(reader, [])]
        missing = [c for c in columns if c not in header]
        if missing:
            raise ValueError(f"{Path(path).name}: missing columns {missing}")
        rows = []
        for values in reader:
            cleaned = [clean_text(v) or None for v in values]
            if not any(cleaned):
                continue
            row = dict(zip(header, cleaned + [None] * (len(header) - len(cleaned))))
            rows.append((reader.line_num, row))
    return rows


def _dedupe(records: list[T], key: Callable[[T], Hashable], label: Callable[[T], str], source: str) -> Loaded[T]:
    groups: dict[Hashable, list[T]] = {}
    issues: list[DataIssue] = []
    for record in records:
        group = groups.setdefault(key(record), [])
        if record in group:
            issues.append(DataIssue("duplicate_row", source, label(record), "exact duplicate row collapsed"))
        else:
            group.append(record)
    for group in groups.values():
        if len(group) > 1:
            issues.append(DataIssue("conflicting_rows", source, label(group[0]), f"{len(group)} different rows share this key; all kept"))
    return tuple(r for group in groups.values() for r in group), tuple(issues)


def _missing(source: str, line: int, field: str) -> DataIssue:
    return DataIssue("missing_field", source, f"line {line}", f"empty {field}; row skipped")


def load_products(path: Path | str) -> Loaded[Product]:
    source = Path(path).name
    records: list[Product] = []
    issues: list[DataIssue] = []
    for line, row in _read_rows(Path(path), PRODUCT_COLUMNS):
        part = canonical_part(row["part_number"])
        if not part:
            issues.append(_missing(source, line, "part_number"))
            continue
        price = None
        if row["list_price"] is not None:
            try:
                price = Decimal(row["list_price"])
            except InvalidOperation:
                issues.append(DataIssue("bad_price", source, part, f"unparseable list_price {row['list_price']!r}; left empty"))
        raw_unit = row["unit"] or ""
        unit = normalize_unit(raw_unit) or raw_unit.upper()
        if unit not in CANONICAL_UNITS:
            issues.append(DataIssue("unknown_unit", source, part, f"unit {raw_unit!r} is not a known unit"))
        records.append(
            Product(
                part_number=part,
                description=row["description"] or "",
                category=row["category"] or "",
                unit=unit,
                list_price=price,
                status=(row["status"] or "").lower(),
                replaced_by=canonical_part(row["replaced_by"]),
                primary_warehouse=row["primary_warehouse"],
            )
        )
    deduped, dup_issues = _dedupe(records, lambda p: p.part_number, lambda p: p.part_number, source)
    return deduped, tuple(issues) + dup_issues


def load_cross_reference(path: Path | str) -> Loaded[CrossRefRow]:
    source = Path(path).name
    records: list[CrossRefRow] = []
    issues: list[DataIssue] = []
    for line, row in _read_rows(Path(path), CROSS_REFERENCE_COLUMNS):
        competitor_part = row["competitor_part_number"]
        target = canonical_part(row["ridgeline_part_number"])
        if not competitor_part or not target:
            field = "competitor_part_number" if not competitor_part else "ridgeline_part_number"
            issues.append(_missing(source, line, field))
            continue
        verified = None
        if row["last_verified"]:
            try:
                verified = date.fromisoformat(row["last_verified"])
            except ValueError:
                issues.append(DataIssue("bad_date", source, competitor_part, f"unparseable last_verified {row['last_verified']!r}"))
        records.append(CrossRefRow(row["competitor"] or "", competitor_part, target, row["notes"], verified))
    deduped, dup_issues = _dedupe(
        records,
        lambda r: (r.competitor.lower(), normalize_part_number(r.competitor_part_number), r.ridgeline_part_number),
        lambda r: r.competitor_part_number,
        source,
    )
    return deduped, tuple(issues) + dup_issues


def load_customers(path: Path | str) -> Loaded[Customer]:
    source = Path(path).name
    records: list[Customer] = []
    issues: list[DataIssue] = []
    for line, row in _read_rows(Path(path), CUSTOMER_COLUMNS):
        if not row["customer_id"] or not row["name"]:
            issues.append(_missing(source, line, "customer_id" if not row["customer_id"] else "name"))
            continue
        records.append(Customer(row["customer_id"], row["name"], row["region"] or "", row["pricing_tier"] or ""))
    deduped, dup_issues = _dedupe(records, lambda c: c.customer_id.upper(), lambda c: c.customer_id, source)
    return deduped, tuple(issues) + dup_issues
