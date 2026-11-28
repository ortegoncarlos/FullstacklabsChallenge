from rfq_fixtures import rfq_01, rfq_02, rfq_03, rfq_05, rfq_06

from ridgeline.extraction import extract


# --- cycle 6: rule-based fallback for Markdown tables ----------------------------

def test_pdf_table_rows_become_lines_without_llm(ref):
    out = extract(rfq_02(), None, ref)

    lines = out.result.lines
    assert len(lines) == 6
    first = lines[0]
    assert first.as_written == "APX-BB-6206ZZ Ball bearing 6206 ZZ shielded 12 EA"
    assert (first.quantity, first.unit, first.part_number_as_written) == (12, "EA", "APX-BB-6206ZZ")
    assert first.description == "Ball bearing 6206 ZZ shielded"
    assert first.flags == []
    assert lines[4].unit == "PR"
    assert out.customer_id == "C1007"  # from the buyer email in the footer


def test_excel_header_row_is_detected_and_other_rows_are_non_items(ref):
    out = extract(rfq_03(), None, ref)

    lines = out.result.lines
    assert [ln.part_number_as_written for ln in lines] == [
        "NF-220418", "NF-220420", None, "NF-118203", "NF-118204", "NF-310077", "NF-505512", "NF-999120"]
    assert [ln.quantity for ln in lines] == [15, 10, 10, 40, 40, 6, 4, 2]
    assert lines[5].unit == "PAIL"
    assert lines[6].note == "cs of 12"
    assert all("ungrounded" not in ln.flags for ln in lines)
    assert out.result.non_item_rows == [
        "Tri-County Water District - Request for Quotation",
        "Bid # TCWD-26-117    Responses due 10/20/2026    Contact: R. Haines, (217) 555-0190",
        "Deliver to Plant 2, 4100 County Rd 9. Dock closes 2pm.",
    ]


def test_same_as_above_row_is_kept_and_flagged(ref):
    line = extract(rfq_03(), None, ref).result.lines[2]
    assert line.description == 'same as above but 1/2"'
    assert "ambiguous_reference" in line.flags
    assert line.note == "same spec as line 2"


def test_table_row_with_bad_quantity_or_unit_is_flagged():
    from ridgeline.extraction.fallback import parse_tables

    md = "| Part | Description | Qty | UOM |\n| --- | --- | --- | --- |\n| X-1 | widget | a few |  |\n"
    [line] = parse_tables(md)[0]
    assert line.quantity is None
    assert set(line.flags) == {"unparseable_quantity", "missing_unit"}
