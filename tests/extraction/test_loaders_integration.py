"""Real loaders (#3) -> rule-based extract(), on the RFQ files in rfqs/ (OCR off)."""

from pathlib import Path

import pytest

from ridgeline.config import Settings
from ridgeline.extraction import extract
from ridgeline.loaders import load

RFQS = Path(__file__).resolve().parents[2] / "rfqs"


def run(name, ref):
    return extract(load(RFQS / name, settings=Settings()), None, ref)


# --- cycle 10: integration with the real loader Markdown ---------------------------

def test_rfq_01_email(ref):
    out = run("rfq_01_email.txt", ref)
    assert [ln.as_written for ln in out.result.lines] == [
        "20 ea 6204-2RS bearings", "10 A42 v-belts", "RL159429 x 3",
        '1/2-13 x 2" grade 8 hex bolts, 2 boxes', "Same grease cartridges as last order, 2 cases"]
    assert out.customer_id == "C1003"
    assert not any(row.startswith(("From:", "To:", "Date:", "Subject:")) for row in out.result.non_item_rows)


def test_rfq_02_pdf(ref):
    out = run("rfq_02_clearwater.pdf", ref)
    assert [ln.part_number_as_written for ln in out.result.lines] == [
        "APX-BB-6206ZZ", "APX-VB-B55", "APX-HF-JIC08-90", "APX-FL-HE10", "APX-GL-A4-L", "APX-BV-SS100"]
    assert [ln.quantity for ln in out.result.lines] == [12, 4, 25, 6, 12, 3]
    assert all(ln.flags == [] for ln in out.result.lines)
    assert out.customer_id == "C1007"


def test_rfq_03_xlsx_grid_row_numbers_and_letters_are_not_content(ref):
    out = run("rfq_03_tricounty.xlsx", ref)
    lines = out.result.lines
    assert [ln.part_number_as_written for ln in lines] == [
        "NF-220418", "NF-220420", None, "NF-118203", "NF-118204", "NF-310077", "NF-505512", "NF-999120"]
    assert lines[0].as_written == "NF-220418 3/4 brass ball valve FP 15 EA"
    assert "ambiguous_reference" in lines[2].flags
    assert all("ungrounded" not in ln.flags for ln in lines)
    assert out.result.non_item_rows == [
        "Tri-County Water District - Request for Quotation",
        "Bid # TCWD-26-117    Responses due 10/20/2026    Contact: R. Haines, (217) 555-0190",
        "Deliver to Plant 2, 4100 County Rd 9. Dock closes 2pm.",
    ]
    assert out.customer_id == "C1010"


def test_rfq_05_chain_loader_intro_is_not_a_non_item(ref):
    out = run("rfq_05_forwarded_chain.txt", ref)
    assert [ln.as_written for ln in out.result.lines] == [
        "3 HP TEFC motor, 1800 rpm, 3 phase - qty 2", '2" flange gaskets 150# - qty 20',
        "food grade grease cartridges - 3 cases"]
    assert all("needs_llm" in ln.flags for ln in out.result.lines)
    assert not any("newest first" in row for row in out.result.non_item_rows)
    assert any("5HP" in row for row in out.result.non_item_rows)
    assert out.customer_id == "C1009"


def test_rfq_06_messy_email(ref):
    out = run("rfq_06_messy.txt", ref)
    assert len(out.result.lines) == 6
    assert out.result.non_item_rows == ["need asap for the crusher rebuild:", "sent from my phone"]
    assert out.customer_id == "C1008"


@pytest.mark.parametrize("name", ["rfq_01_email.txt", "rfq_02_clearwater.pdf", "rfq_03_tricounty.xlsx",
                                  "rfq_05_forwarded_chain.txt", "rfq_06_messy.txt"])
def test_no_loader_boilerplate_in_non_items(name, ref):
    rows = run(name, ref).result.non_item_rows
    assert not any(r.startswith(("Row ", "All rows are kept", "Messages are listed")) for r in rows)
    assert all(not r.strip().isdigit() for r in rows)
