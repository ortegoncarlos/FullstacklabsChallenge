"""Contract with matching (#6): description is the clean item text, no qty/uom tokens.
OCR "(confidence ...)" suffixes never reach as_written/description."""

from rfq_fixtures import rfq_01, rfq_04, rfq_05

from ridgeline.extraction import extract
from ridgeline.extraction.prompt import SYSTEM_PROMPT
from ridgeline.llm import FakeLLM
from ridgeline.schemas import ExtractedLine, ExtractionResult


# --- cycle 9: clean descriptions and OCR lines -------------------------------------

def test_prompt_asks_for_description_without_quantity():
    assert "description" in SYSTEM_PROMPT and "without the quantity" in SYSTEM_PROMPT
    assert "(confidence" in SYSTEM_PROMPT


def test_email_fallback_description_has_no_quantity_or_unit(ref):
    lines = extract(rfq_01(), None, ref).result.lines
    assert [ln.description for ln in lines] == [
        "6204-2RS bearings",
        "10 A42 v-belts",  # no trivially parseable qty: left as written (needs_llm)
        "RL159429",
        '1/2-13 x 2" grade 8 hex bolts',
        "Same grease cartridges as last order",
    ]
    chain = extract(rfq_05(), None, ref).result.lines
    assert chain[0].description == "3 HP TEFC motor, 1800 rpm, 3 phase"


def test_ocr_fallback_lines_drop_the_confidence_suffix_and_stay_grounded(ref):
    lines = extract(rfq_04(), None, ref).result.lines
    by_text = {ln.as_written: ln for ln in lines}
    brgs = by_text["6205 2RS brgs x 30"]
    assert (brgs.quantity, brgs.description) == (30, "6205 2RS brgs")
    chain = by_text["#40 chain 10ft x 2 bx"]
    assert (chain.quantity, chain.unit, chain.description) == (2, "bx", "#40 chain 10ft")
    assert "ambiguous_reference" in by_text["grease - the usual"].flags
    assert not any("confidence" in ln.as_written or "confidence" in (ln.description or "") for ln in lines)
    assert all("ungrounded" not in ln.flags for ln in lines)
    assert "thx! need by Thurs" not in by_text  # sign-off


def test_llm_confidence_suffix_is_stripped_and_line_is_grounded(ref):
    fake = FakeLLM([ExtractionResult(customer_hint=None, non_item_rows=[], lines=[ExtractedLine(
        as_written="6205 2RS brgs x 30 (confidence 0.92)", quantity=30, unit=None, part_number_as_written=None,
        description="6205 2RS brgs (confidence 0.92)", flags=["missing_unit"], note=None)])])
    [line] = extract(rfq_04(), fake, ref).result.lines
    assert line.as_written == "6205 2RS brgs x 30"
    assert line.description == "6205 2RS brgs"
    assert line.flags == ["missing_unit"]
