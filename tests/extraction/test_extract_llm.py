from rfq_fixtures import rfq_01, rfq_05

from ridgeline.extraction import extract
from ridgeline.llm import FakeLLM
from ridgeline.schemas import ExtractedLine, ExtractionResult


def line(as_written, quantity=None, unit=None, part=None, desc=None, flags=(), note=None):
    return ExtractedLine(as_written=as_written, quantity=quantity, unit=unit, part_number_as_written=part,
                         description=desc, flags=list(flags), note=note)


RFQ_01_RESULT = ExtractionResult(
    customer_hint="Mesa Fabrication",
    lines=[
        line("20 ea 6204-2RS bearings", 20, "ea", "6204-2RS", "bearings"),
        line("10 A42 v-belts", 10, None, "A42", "v-belts", ["missing_unit"]),
        line("RL159429 x 3", 3, None, "RL159429", None, ["missing_unit"]),
    ],
    non_item_rows=["Thanks,", "Luis Ortega"],
)


# --- cycle 2: happy path with a fake LLM --------------------------------------

def test_extract_uses_llm_result_and_sets_customer_from_sender(ref):
    fake = FakeLLM([RFQ_01_RESULT])

    out = extract(rfq_01(), fake, ref)

    assert [ln.as_written for ln in out.result.lines] == [ln.as_written for ln in RFQ_01_RESULT.lines]
    assert out.result.lines[0].flags == []
    assert out.result.non_item_rows == ["Thanks,", "Luis Ortega"]
    assert (out.customer_id, out.customer_name) == ("C1003", "Mesa Fabrication")
    assert out.flags == []
    # the model reads the loader's Markdown and the extraction rules
    assert "20 ea 6204-2RS bearings" in fake.calls[0]["user"]
    assert "price" in fake.calls[0]["system"].lower()
    assert fake.calls[0]["schema"] is ExtractionResult
