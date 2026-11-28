"""Hand-built drafts for all six RFQs must pass check_submission.py's own per-RFQ checks."""

import importlib.util
from pathlib import Path

import pytest

from ridgeline.schemas import Flag, LineItem, RFQDraft

ROOT = Path(__file__).resolve().parents[2]


def load_checker():
    spec = importlib.util.spec_from_file_location("check_submission", ROOT / "check_submission.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = load_checker()


def drafts():
    exact = dict(match_method="ridgeline_part_number", confidence=1.0)
    yield RFQDraft(
        rfq_id="rfq_01_email", customer_id="C1003", customer_name="Mesa Fabrication",
        lines=[
            LineItem.build(line=1, as_written="RL159429 x 3", quantity=3, unit="EA",
                           ridgeline_part_number="RL159429", **exact),
            LineItem.build(line=2, as_written='1/2-13 x 2" grade 8 hex bolts, 2 boxes', quantity=2,
                           unit="BX", ridgeline_part_number="RL100000", match_method="description",
                           confidence=0.62),
            LineItem.build(line=3, as_written="Same grease cartridges as last order, 2 cases",
                           quantity=2, unit="CS", note="refers to a previous order"),
        ],
    )
    yield RFQDraft(
        rfq_id="rfq_02_clearwater", customer_id=None, customer_name=None,
        lines=[
            LineItem.build(line=1, as_written="APX-VB-B55 qty 4", quantity=4, unit="EA",
                           ridgeline_part_number="RL125203", match_method="cross_reference",
                           confidence=0.95),
            LineItem.build(line=2, as_written="misc fittings, qty TBD", quantity="TBD", unit=None),
        ],
        non_item_rows=["Subtotal", "Freight"],
    )
    yield RFQDraft(
        rfq_id="rfq_03_tricounty", customer_id="C1004", customer_name="Kowalski Machine Works",
        lines=[
            LineItem.build(line=1, as_written="MRD984642 | 10", quantity="10", unit="EA",
                           ridgeline_part_number="RL195448", match_method="cross_reference",
                           confidence=0.9, flags=[Flag.CROSS_REF_NOTE], note="pkg qty differs"),
        ],
    )
    yield RFQDraft.stub("rfq_04_handwritten", "photo source: needs OCR or a vision model",
                        as_written="rfqs/rfq_04_handwritten.png")
    yield RFQDraft(
        rfq_id="rfq_05_forwarded_chain", customer_id=None, customer_name=None,
        lines=[
            LineItem.build(line=1, as_written="6204-2RS bearings, make it 30 not 20", quantity=30,
                           unit="EA", ridgeline_part_number="RL100001", match_method="llm",
                           confidence=0.7, note="quantity amended in the newest message"),
        ],
    )
    yield RFQDraft(
        rfq_id="rfq_06_messy",
        lines=[
            LineItem.build(line=1, as_written="the usual belts", quantity=None, unit=None),
            LineItem.build(line=2, as_written="NF-220420 x2", quantity=2, unit="EA",
                           ridgeline_part_number="RL179507", match_method="cross_reference",
                           confidence=0.85),
        ],
        customer_name="unknown sender",
    )


DRAFTS = {d.rfq_id: d for d in drafts()}


def test_all_six_rfqs_covered():
    assert set(DRAFTS) == {name.removesuffix(".json") for name in checker.OUTPUT_FILES}


@pytest.mark.parametrize("rfq_id", sorted(DRAFTS))
def test_draft_passes_checker(tmp_path, rfq_id):
    path = DRAFTS[rfq_id].write(tmp_path)
    data, fails, warns = checker._load_json(path, path.name)
    assert fails == [] and warns == []
    fails, warns = checker._validate_output(data, rfq_id)
    assert fails == [], fails
    assert warns == [], warns


def test_checker_catches_a_broken_draft(tmp_path):
    """Sanity check that the checker is really wired in."""
    data = DRAFTS["rfq_01_email"].to_output_dict()
    data["lines"][0]["price"] = 9.99
    del data["lines"][1]["confidence"]
    fails, warns = checker._validate_output(data, "rfq_01_email")
    assert any("confidence" in f for f in fails)
    assert any("price" in w for w in warns)


def test_stub_is_rejected_by_checker_for_extracted_rfqs():
    data = RFQDraft.stub("rfq_01_email", "cannot read").to_output_dict()
    fails, _ = checker._validate_output(data, "rfq_01_email")
    assert any("can't be stubbed" in f for f in fails)
