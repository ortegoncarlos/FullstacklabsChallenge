from rfq_fixtures import rfq_02, rfq_05

from ridgeline.extraction import extract
from ridgeline.llm import FakeLLM
from ridgeline.schemas import ExtractedLine, ExtractionResult


def line(as_written, quantity=None, unit=None, part=None, flags=(), note=None):
    return ExtractedLine(as_written=as_written, quantity=quantity, unit=unit, part_number_as_written=part,
                         description=None, flags=list(flags), note=note)


def run(rfq, ref, *lines):
    fake = FakeLLM([ExtractionResult(customer_hint=None, lines=list(lines), non_item_rows=[])])
    return extract(rfq, fake, ref).result.lines


# --- cycle 4: deterministic grounding ------------------------------------------

def test_table_row_is_grounded_despite_pipes_case_and_spacing(ref):
    [ln] = run(rfq_02(), ref, line("apx-bb-6206zz   Ball bearing 6206 ZZ shielded 12 EA", 12, "EA", "APX-BB-6206ZZ"))
    assert ln.flags == []


def test_invented_text_is_flagged_ungrounded_but_kept(ref):
    [ln] = run(rfq_02(), ref, line("APX-ZZ-9999 Hydraulic pump 2 EA", 2, "EA", "APX-ZZ-9999"))
    assert ln.flags == ["ungrounded"]
    assert ln.as_written == "APX-ZZ-9999 Hydraulic pump 2 EA"


def test_quantity_not_in_as_written_is_ungrounded(ref):
    [ln] = run(rfq_02(), ref, line("APX-VB-B55 V-belt B55", 40, "EA", "APX-VB-B55"))
    assert "ungrounded" in ln.flags


def test_part_number_not_in_source_is_ungrounded(ref):
    [ln] = run(rfq_02(), ref, line("V-belt B55 4 EA", 4, "EA", "RL123456"))
    assert "ungrounded" in ln.flags


def test_amended_quantity_may_differ_from_as_written(ref):
    [ln] = run(rfq_05(), ref, line('2" flange gaskets 150# - qty 20', 40, None, None, ["amended", "missing_unit"],
                                   "qty 20 -> 40 per Rick Dawson"))
    assert "ungrounded" not in ln.flags


def test_existing_flags_are_kept_and_ungrounded_is_not_duplicated(ref):
    [ln] = run(rfq_02(), ref, line("made up", 1, None, None, ["missing_unit", "ungrounded"]))
    assert ln.flags == ["missing_unit", "ungrounded"]


def test_truncated_as_written_without_letters_is_ungrounded(ref):
    # seen live: a routed model cut '2" flange gaskets 150# - qty 20' at the quote, leaving "2"
    [ln] = run(rfq_05(), ref, line("2", 40, None, None, ["amended"], "qty 20 -> 40"))
    assert "ungrounded" in ln.flags
