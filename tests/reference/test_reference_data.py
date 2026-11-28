import time
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from ridgeline.reference import ReferenceData
from ridgeline.reference.models import CrossRefRow, Customer, Product

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def ref():
    return ReferenceData.load(REPO)


def product(part, status="active", replaced_by=None, price="1.00"):
    return Product(part, f"item {part}", "Misc", "EA", Decimal(price), status, replaced_by, "DAL")


def xref(comp_part, target, notes=None, competitor="Apex Industrial"):
    return CrossRefRow(competitor, comp_part, target, notes, date(2024, 6, 3))


def issue_kinds(data):
    return sorted({i.kind for i in data.issues})


# --- real data --------------------------------------------------------------


def test_load_defaults_to_repo_root():
    assert len(ReferenceData.load().products) == 200


def test_builds_fast():
    start = time.perf_counter()
    ReferenceData.load(REPO)
    assert time.perf_counter() - start < 1.0


@pytest.mark.parametrize("raw", ["RL159429", "rl-159429", "159429", "RL 159 429", "P/N: RL159429"])
def test_get_product_by_messy_ridgeline_number(ref, raw):
    assert ref.get_product(raw).description.startswith("ANSI #40 roller chain, riveted")


def test_unknown_part_is_none(ref):
    assert ref.get_product("RL000000") is None
    assert ref.find_products("") == ()


def test_resolve_real_discontinued_part(ref):
    r = ref.resolve("RL150432")
    assert r.reason == "discontinued_replaced"
    assert r.product.part_number == "RL120374"


@pytest.mark.parametrize(
    "raw, target",
    [
        ("APX-BB-6206ZZ", "RL178907"),  # rfq_02 line 1
        ("apx bb 6206zz", "RL178907"),
        ("APX-VB-B55", "RL125203"),
        ("NF-220418", "RL134741"),  # rfq_03 line 1
        ("NF220420", "RL179507"),
    ],
)
def test_competitor_lookup(ref, raw, target):
    (hit,) = ref.lookup_competitor(raw)
    assert hit.row.ridgeline_part_number == target
    assert hit.resolution.product.part_number == target
    assert hit.resolution.reason is None


def test_competitor_lookup_follows_discontinued_target(ref):
    (hit,) = ref.lookup_competitor("APX-HF-JIC08-90")  # rfq_02 line 3
    assert hit.row.ridgeline_part_number == "RL150432"
    assert hit.resolution.reason == "discontinued_replaced"
    assert hit.resolution.product.part_number == "RL120374"


def test_competitor_lookup_keeps_notes(ref):
    (hit,) = ref.lookup_competitor("NF-118204")  # rfq_03, "check thickness"
    assert hit.row.notes == "check thickness"


def test_competitor_mapping_to_two_parts_returns_both(ref):
    hits = ref.lookup_competitor("NF-610338")
    assert sorted(h.row.ridgeline_part_number for h in hits) == ["RL107716", "RL177128"]


def test_competitor_not_in_cross_reference(ref):
    assert ref.lookup_competitor("NF-778812") == ()  # rfq_06
    assert ref.lookup_competitor("APX-FL-HE10") == ()  # rfq_02 line 4


def test_competitor_filter(ref):
    assert ref.lookup_competitor("NF-220418", competitor="northfield supply")
    assert ref.lookup_competitor("NF-220418", competitor="Apex Industrial") == ()


def test_real_cross_reference_issues(ref):
    ambiguous = [i for i in ref.issues if i.kind == "crossref_ambiguous"]
    assert [i.key for i in ambiguous] == ["NF-610338"]
    discontinued = [i for i in ref.issues if i.kind == "crossref_target_discontinued"]
    assert [i.key for i in discontinued] == ["APX-HF-JIC08-90"]


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        ({"name": "Clearwater Bottling Co."}, ["C1007"]),
        ({"name": "clearwater bottling company"}, ["C1007"]),
        ({"name": "TRI-COUNTY WATER DISTRICT"}, ["C1010"]),
        ({"email": "Luis Ortega <lortega@mesafab.example>"}, ["C1003"]),
        ({"email": "npatel@lakeshorefoods.example"}, ["C1009"]),
        ({"email": "dispatch@granitepeakmining.example"}, ["C1008"]),
        ({"email": "kellis@clearwaterbottling.example"}, ["C1007"]),
        ({"email": "someone@gmail.com"}, []),
        ({"name": "Unknown Corp"}, []),
        ({}, []),
    ],
)
def test_find_customers(ref, kwargs, expected):
    assert [c.customer_id for c in ref.find_customers(**kwargs)] == expected


def test_no_api_invents_prices(ref):
    # The only price is the loaded list_price; nothing on ReferenceData computes one.
    assert not [name for name in dir(ref) if "price" in name.lower()]
    assert ref.get_product("RL172132").list_price == Decimal("9.35")


# --- synthetic edge cases -----------------------------------------------------


def test_synthetic_cross_reference_issues():
    data = ReferenceData.build(
        products=[product("RL100001"), product("RL100002", "discontinued", "RL100003"), product("RL100003")],
        cross_reference=[
            xref("APX-1", "RL100001"),
            xref("APX-1", "RL100003"),  # ambiguous
            xref("APX-2", "RL999999"),  # target missing
            xref("APX-3", "RL100002"),  # target discontinued (replaced)
            xref("NF-4", "RL100001", competitor="Northfield Supply"),  # many-to-one is fine
        ],
        customers=[],
    )
    by_kind = {}
    for i in data.issues:
        by_kind.setdefault(i.kind, []).append(i.key)
    assert by_kind == {
        "crossref_ambiguous": ["APX-1"],
        "crossref_target_missing": ["APX-2"],
        "crossref_target_discontinued": ["APX-3"],
    }
    (missing,) = data.lookup_competitor("APX-2")
    assert missing.resolution.reason == "unknown_part"
    assert missing.resolution.product is None


def test_same_number_from_two_competitors_is_flagged_but_filterable():
    # RFQs often don't say which competitor a number is from, so flag it.
    data = ReferenceData.build(
        products=[product("RL100001"), product("RL100002")],
        cross_reference=[xref("X-1", "RL100001"), xref("X-1", "RL100002", competitor="MRO Direct")],
        customers=[],
    )
    assert [i.kind for i in data.issues] == ["crossref_ambiguous"]
    assert len(data.lookup_competitor("X-1")) == 2
    assert len(data.lookup_competitor("X-1", competitor="MRO Direct")) == 1


def test_broken_replacement_chains_are_reported():
    data = ReferenceData.build(
        products=[
            product("RL100001", "discontinued", "RL100002"),
            product("RL100002", "discontinued", "RL100001"),
            product("RL100003", "discontinued", "RL999999"),
            product("RL100004", "discontinued"),
            product("RL100005", "active", "RL100001"),
        ],
        cross_reference=[],
        customers=[],
    )
    reasons = sorted((i.key, i.detail.split(":")[0]) for i in data.issues if i.kind == "broken_replacement")
    assert reasons == [
        ("RL100001", "replacement_cycle"),
        ("RL100002", "replacement_cycle"),
        ("RL100003", "replacement_missing"),
        ("RL100004", "discontinued_no_replacement"),
    ]
    assert [i.key for i in data.issues if i.kind == "active_with_replaced_by"] == ["RL100005"]
    assert data.resolve("RL100005").product.part_number == "RL100005"  # status wins


def test_conflicting_products_are_not_silently_picked():
    data = ReferenceData.build(
        products=[product("RL100001", price="1.00"), product("RL100001", price="2.00")],
        cross_reference=[],
        customers=[],
    )
    assert len(data.find_products("RL100001")) == 2
    assert data.get_product("RL100001") is None
    assert data.resolve("RL100001").reason == "ambiguous_part"


def test_customer_name_collision_is_reported():
    data = ReferenceData.build(
        products=[],
        cross_reference=[],
        customers=[Customer("C1", "Acme Co.", "West", "standard"), Customer("C2", "ACME", "East", "contract")],
    )
    assert [i.kind for i in data.issues] == ["customer_name_collision"]
    assert [c.customer_id for c in data.find_customers(name="acme")] == ["C1", "C2"]
