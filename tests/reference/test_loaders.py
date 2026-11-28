import dataclasses
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from ridgeline.reference.loaders import load_cross_reference, load_customers, load_products
from ridgeline.reference.models import CrossRefRow, Customer, Product

REPO = Path(__file__).resolve().parents[2]

PRODUCT_HEADER = "part_number,description,category,unit,list_price,status,replaced_by,primary_warehouse\n"
XREF_HEADER = "competitor,competitor_part_number,ridgeline_part_number,notes,last_verified\n"


def write(tmp_path, name, text, encoding="utf-8"):
    path = tmp_path / name
    path.write_text(text, encoding=encoding)
    return path


def kinds(issues):
    return [i.kind for i in issues]


# --- real files -------------------------------------------------------------


def test_load_real_products():
    products, issues = load_products(REPO / "products.csv")
    assert len(products) == 200
    by_part = {p.part_number: p for p in products}
    bearing = by_part["RL171482"]
    assert bearing == Product(
        part_number="RL171482",
        description="Deep groove ball bearing 6204-2RS, rubber sealed both sides",
        category="Bearings",
        unit="EA",
        list_price=Decimal("8.40"),
        status="active",
        replaced_by=None,
        primary_warehouse="DAL",
    )
    old = by_part["RL150432"]
    assert old.status == "discontinued"
    assert old.replaced_by == "RL120374"
    assert not old.is_active
    assert issues == ()


def test_load_real_cross_reference_keeps_notes_and_dates():
    rows, _ = load_cross_reference(REPO / "cross_reference.csv")
    assert len(rows) == 52
    first = rows[0]
    assert first == CrossRefRow(
        competitor="MRO Direct",
        competitor_part_number="MRD984642",
        ridgeline_part_number="RL195448",
        notes="pkg qty differs",
        last_verified=date(2025, 1, 22),
    )
    no_date = next(r for r in rows if r.competitor_part_number == "APX-VB-B55")
    assert no_date.notes is None and no_date.last_verified is None


def test_load_real_customers():
    customers, issues = load_customers(REPO / "customers.csv")
    assert len(customers) == 10
    assert customers[0] == Customer("C1001", "Halvorsen Packaging", "Central", "contract")
    assert issues == ()


def test_records_are_frozen():
    products, _ = load_products(REPO / "products.csv")
    with pytest.raises(dataclasses.FrozenInstanceError):
        products[0].list_price = Decimal("0")  # prices must never be modified


# --- robustness -------------------------------------------------------------


def test_bom_whitespace_and_empty_cells(tmp_path):
    path = write(
        tmp_path,
        "p.csv",
        " part_number , description ,category,unit,list_price,status,replaced_by,primary_warehouse\n"
        "  RL100001 ,  Widget  ,Misc, ea ,1.50, Active ,  ,\n",
        encoding="utf-8-sig",
    )
    (product,), issues = load_products(path)
    assert product.part_number == "RL100001"
    assert product.description == "Widget"
    assert product.unit == "EA"
    assert product.status == "active"
    assert product.replaced_by is None
    assert product.primary_warehouse is None
    assert issues == ()


def test_exact_duplicate_rows_are_reported_and_collapsed(tmp_path):
    row = "RL100001,Widget,Misc,EA,1.50,active,,DAL\n"
    path = write(tmp_path, "p.csv", PRODUCT_HEADER + row + row)
    products, issues = load_products(path)
    assert len(products) == 1
    assert kinds(issues) == ["duplicate_row"]
    assert issues[0].key == "RL100001"


def test_conflicting_rows_are_reported_and_both_kept(tmp_path):
    path = write(
        tmp_path,
        "p.csv",
        PRODUCT_HEADER
        + "RL100001,Widget,Misc,EA,1.50,active,,DAL\n"
        + "rl-100001,Widget,Misc,EA,1.75,active,,DAL\n",
    )
    products, issues = load_products(path)
    assert len(products) == 2  # no silent pick
    assert kinds(issues) == ["conflicting_rows"]


def test_missing_part_number_is_skipped_and_reported(tmp_path):
    path = write(tmp_path, "p.csv", PRODUCT_HEADER + ",Widget,Misc,EA,1.50,active,,DAL\n")
    products, issues = load_products(path)
    assert products == ()
    assert kinds(issues) == ["missing_field"]


def test_bad_price_is_none_not_invented(tmp_path):
    path = write(tmp_path, "p.csv", PRODUCT_HEADER + "RL100001,Widget,Misc,EA,call,active,,DAL\n")
    (product,), issues = load_products(path)
    assert product.list_price is None
    assert kinds(issues) == ["bad_price"]


def test_price_is_kept_exactly(tmp_path):
    path = write(tmp_path, "p.csv", PRODUCT_HEADER + "RL100001,Widget,Misc,EA,9.35,active,,DAL\n")
    (product,), _ = load_products(path)
    assert product.list_price == Decimal("9.35")


def test_unknown_product_unit_is_reported(tmp_path):
    path = write(tmp_path, "p.csv", PRODUCT_HEADER + "RL100001,Widget,Misc,DRUM,1,active,,DAL\n")
    (product,), issues = load_products(path)
    assert product.unit == "DRUM"
    assert kinds(issues) == ["unknown_unit"]


def test_missing_column_raises(tmp_path):
    path = write(tmp_path, "p.csv", "part_number,description\nRL100001,Widget\n")
    with pytest.raises(ValueError, match="missing columns"):
        load_products(path)


def test_blank_lines_are_ignored(tmp_path):
    path = write(tmp_path, "c.csv", "customer_id,name,region,pricing_tier\n\n,,,\nC1,Acme,West,standard\n")
    customers, issues = load_customers(path)
    assert [c.customer_id for c in customers] == ["C1"]
    assert issues == ()


def test_cross_reference_duplicates_and_bad_date(tmp_path):
    row = "Apex Industrial,APX-1,RL100001,,2024-06-03\n"
    path = write(
        tmp_path,
        "x.csv",
        XREF_HEADER + row + row + "Apex Industrial,APX-2,RL100002,,06/03/2024x\n",
    )
    rows, issues = load_cross_reference(path)
    assert len(rows) == 2
    assert sorted(kinds(issues)) == ["bad_date", "duplicate_row"]


def test_duplicate_customer_ids_conflict(tmp_path):
    path = write(
        tmp_path,
        "c.csv",
        "customer_id,name,region,pricing_tier\nC1,Acme,West,standard\nC1,Acme Corp,East,contract\n",
    )
    customers, issues = load_customers(path)
    assert len(customers) == 2
    assert kinds(issues) == ["conflicting_rows"]
