"""ReferenceData: indexes over products, cross-reference and customers.

Build once (``ReferenceData.load()``), then look things up with messy input
straight from an RFQ. Lookups never guess: ambiguous or broken data comes
back with a reason the caller can turn into a flag.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .loaders import load_cross_reference, load_customers, load_products
from .models import CrossRefRow, Customer, DataIssue, Product
from .normalize import email_domain_hint, name_matches_domain_hint, normalize_customer_name, normalize_part_number, ridgeline_key
from .replacements import Resolution, resolve_replacement

REPO_ROOT = Path(__file__).resolve().parents[3]
AMBIGUOUS_PART = "ambiguous_part"


@dataclass(frozen=True)
class CrossRefHit:
    row: CrossRefRow  # keeps competitor, notes ("pkg qty differs", ...) and last_verified
    resolution: Resolution  # target resolved through replaced_by; product None if broken


def part_key(raw: str | None) -> str:
    """Index key for a part number: canonical RL number, else the compact form."""
    return ridgeline_key(raw) or normalize_part_number(raw)


def _group(items: Iterable, key) -> dict:
    groups: dict = {}
    for item in items:
        groups.setdefault(key(item), []).append(item)
    return {k: tuple(v) for k, v in groups.items()}


class ReferenceData:
    def __init__(
        self,
        products: tuple[Product, ...],
        cross_reference: tuple[CrossRefRow, ...],
        customers: tuple[Customer, ...],
        issues: tuple[DataIssue, ...],
    ):
        self.products = products
        self.cross_reference = cross_reference
        self.customers = customers
        self._products_by_key = _group(products, lambda p: part_key(p.part_number))
        self._unique_products = {p.part_number: p for p in products if len(self._products_by_key[part_key(p.part_number)]) == 1}
        self._xref_by_key = _group(cross_reference, lambda r: normalize_part_number(r.competitor_part_number))
        self._customers_by_name = _group(customers, lambda c: normalize_customer_name(c.name))
        self.issues = tuple(issues) + self._check_products() + self._check_cross_reference() + self._check_customers()

    # -- construction -------------------------------------------------------

    @classmethod
    def build(
        cls,
        products: Iterable[Product],
        cross_reference: Iterable[CrossRefRow],
        customers: Iterable[Customer],
        issues: Iterable[DataIssue] = (),
    ) -> ReferenceData:
        return cls(tuple(products), tuple(cross_reference), tuple(customers), tuple(issues))

    @classmethod
    def load(cls, root: Path | str | None = None) -> ReferenceData:
        """Load ``products.csv``, ``cross_reference.csv`` and ``customers.csv`` from ``root``."""
        root = Path(root) if root else REPO_ROOT
        products, p_issues = load_products(root / "products.csv")
        xrefs, x_issues = load_cross_reference(root / "cross_reference.csv")
        customers, c_issues = load_customers(root / "customers.csv")
        return cls.build(products, xrefs, customers, p_issues + x_issues + c_issues)

    # -- lookups ------------------------------------------------------------

    def find_products(self, raw: str | None) -> tuple[Product, ...]:
        """All products whose part number matches ``raw`` (more than one = conflict)."""
        key = part_key(raw)
        return self._products_by_key.get(key, ()) if key else ()

    def get_product(self, raw: str | None) -> Product | None:
        """The product for ``raw`` if exactly one matches, else None."""
        found = self.find_products(raw)
        return found[0] if len(found) == 1 else None

    def resolve(self, raw: str | None) -> Resolution:
        """Product for ``raw`` followed through ``replaced_by`` to an active part."""
        found = self.find_products(raw)
        if len(found) > 1:
            key = found[0].part_number
            return Resolution(key, None, None, (key,), AMBIGUOUS_PART)
        part = found[0].part_number if found else part_key(raw)
        return resolve_replacement(part, self._unique_products)

    def lookup_competitor(self, raw: str | None, competitor: str | None = None) -> tuple[CrossRefHit, ...]:
        """Cross-reference rows for a competitor part number (all of them, if several)."""
        rows = self._xref_by_key.get(normalize_part_number(raw), ()) if raw else ()
        if competitor:
            wanted = normalize_customer_name(competitor)
            rows = tuple(r for r in rows if normalize_customer_name(r.competitor) == wanted)
        return tuple(CrossRefHit(r, self.resolve(r.ridgeline_part_number)) for r in rows)

    def find_customers(self, name: str | None = None, email: str | None = None) -> tuple[Customer, ...]:
        """Candidate customers by exact normalized name and/or email-domain hint."""
        found: list[Customer] = []
        if name:
            found += self._customers_by_name.get(normalize_customer_name(name), ())
        hint = email_domain_hint(email)
        if hint:
            found += [c for c in self.customers if name_matches_domain_hint(c.name, hint)]
        return tuple(dict.fromkeys(found))

    # -- data-quality checks --------------------------------------------------

    def _check_products(self) -> tuple[DataIssue, ...]:
        issues = []
        for p in self.products:
            if p.is_active and p.replaced_by:
                issues.append(DataIssue("active_with_replaced_by", "products", p.part_number, f"active but replaced_by={p.replaced_by}; treated as active"))
            elif not p.is_active:
                r = self.resolve(p.part_number)
                if not r.ok and r.reason != AMBIGUOUS_PART:
                    issues.append(DataIssue("broken_replacement", "products", p.part_number, f"{r.reason}: chain {' -> '.join(r.chain)}"))
        return tuple(issues)

    def _check_cross_reference(self) -> tuple[DataIssue, ...]:
        issues = []
        for rows in self._xref_by_key.values():
            targets = sorted({r.ridgeline_part_number for r in rows})
            if len(targets) > 1:
                issues.append(DataIssue("crossref_ambiguous", "cross_reference", rows[0].competitor_part_number, f"maps to {', '.join(targets)}"))
        for row in self.cross_reference:
            found = self.find_products(row.ridgeline_part_number)
            if not found:
                issues.append(DataIssue("crossref_target_missing", "cross_reference", row.competitor_part_number, f"{row.ridgeline_part_number} not in products"))
            elif not any(p.is_active for p in found):
                r = self.resolve(row.ridgeline_part_number)
                outcome = f"replaced by {r.product.part_number}" if r.ok else r.reason
                issues.append(DataIssue("crossref_target_discontinued", "cross_reference", row.competitor_part_number, f"{row.ridgeline_part_number} is {found[0].status}; {outcome}"))
        return tuple(issues)

    def _check_customers(self) -> tuple[DataIssue, ...]:
        return tuple(
            DataIssue("customer_name_collision", "customers", name, f"{', '.join(c.customer_id for c in group)} share this name")
            for name, group in self._customers_by_name.items()
            if len(group) > 1
        )
