from decimal import Decimal

import pytest

from ridgeline.reference.models import Product
from ridgeline.reference.replacements import resolve_replacement


def product(part, status="active", replaced_by=None):
    return Product(part, f"item {part}", "Misc", "EA", Decimal("1.00"), status, replaced_by, "DAL")


def catalog(*products):
    return {p.part_number: p for p in products}


def test_active_part_resolves_to_itself():
    cat = catalog(product("RL1"))
    r = resolve_replacement("RL1", cat)
    assert r.product == cat["RL1"]
    assert r.original == cat["RL1"]
    assert r.chain == ("RL1",)
    assert r.reason is None
    assert r.ok and not r.replaced


def test_discontinued_part_resolves_to_active_replacement():
    cat = catalog(product("RL1", "discontinued", "RL2"), product("RL2"))
    r = resolve_replacement("RL1", cat)
    assert r.product == cat["RL2"]
    assert r.original == cat["RL1"]
    assert r.chain == ("RL1", "RL2")
    assert r.reason == "discontinued_replaced"
    assert r.ok and r.replaced


def test_multi_hop_chain():
    cat = catalog(
        product("RL1", "discontinued", "RL2"),
        product("RL2", "obsolete", "RL3"),
        product("RL3"),
    )
    r = resolve_replacement("RL1", cat)
    assert r.product.part_number == "RL3"
    assert r.chain == ("RL1", "RL2", "RL3")
    assert r.reason == "discontinued_replaced"


@pytest.mark.parametrize(
    "products",
    [
        (product("RL1", "discontinued", "RL2"), product("RL2", "discontinued", "RL1")),
        (product("RL1", "discontinued", "RL1"),),
        (
            product("RL1", "discontinued", "RL2"),
            product("RL2", "discontinued", "RL3"),
            product("RL3", "discontinued", "RL2"),
        ),
    ],
    ids=["two-cycle", "self-cycle", "tail-cycle"],
)
def test_cycle_is_detected_and_not_resolved(products):
    r = resolve_replacement("RL1", catalog(*products))
    assert r.product is None
    assert r.reason == "replacement_cycle"
    assert not r.ok
    assert r.original.part_number == "RL1"
    # stops at the first repeat: every part visited exactly once
    assert len(r.chain) == len(set(r.chain)) == len(products)


def test_missing_replacement_target():
    cat = catalog(product("RL1", "discontinued", "RL999"))
    r = resolve_replacement("RL1", cat)
    assert r.product is None
    assert r.reason == "replacement_missing"
    assert r.chain == ("RL1", "RL999")


def test_discontinued_without_replacement():
    cat = catalog(product("RL1", "discontinued"))
    r = resolve_replacement("RL1", cat)
    assert r.product is None
    assert r.original == cat["RL1"]
    assert r.reason == "discontinued_no_replacement"


def test_unknown_part():
    r = resolve_replacement("RL404", catalog(product("RL1")))
    assert r.product is None and r.original is None
    assert r.reason == "unknown_part"
    assert r.chain == ()


def test_real_discontinued_hydraulic_elbow():
    from pathlib import Path

    from ridgeline.reference.loaders import load_products

    products, _ = load_products(Path(__file__).resolve().parents[2] / "products.csv")
    r = resolve_replacement("RL150432", catalog(*products))
    assert r.reason == "discontinued_replaced"
    assert r.product.part_number == "RL120374"
    assert r.product.list_price == Decimal("11.90")  # replacement's own price, untouched
