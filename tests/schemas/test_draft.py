import json

import pytest
from pydantic import ValidationError

from ridgeline.schemas import Flag, LineItem, RFQDraft, RFQInput, SourceType


def line(n, **kw):
    return LineItem.build(line=n, as_written=f"item {n}", quantity=1, unit="EA",
                          ridgeline_part_number=f"RL10000{n}", match_method="ridgeline_part_number",
                          confidence=1.0, **kw)


def test_draft_output_has_exactly_top_level_keys():
    draft = RFQDraft(rfq_id="rfq_01_email", customer_id="C1003", customer_name="Mesa Fabrication",
                     lines=[line(1), line(2)])
    out = draft.to_output_dict()
    assert list(out) == ["rfq_id", "customer_id", "customer_name", "lines", "non_item_rows"]
    assert out["non_item_rows"] == []
    assert json.loads(draft.to_json()) == out


def test_unknown_customer_allowed_as_null():
    out = RFQDraft(rfq_id="rfq_06_messy", lines=[line(1)]).to_output_dict()
    assert out["customer_id"] is None and out["customer_name"] is None


def test_draft_rejects_extra_fields():
    with pytest.raises(ValidationError):
        RFQDraft(rfq_id="x", lines=[line(1)], total_price=10)


def test_draft_requires_lines():
    with pytest.raises(ValidationError):
        RFQDraft(rfq_id="x", lines=[])


def test_draft_rejects_broken_line_sequence():
    with pytest.raises(ValidationError, match="1, 2, 3"):
        RFQDraft(rfq_id="x", lines=[line(1), line(3)])


def test_write_uses_rfq_id_as_file_name(tmp_path):
    path = RFQDraft(rfq_id="rfq_01_email", lines=[line(1)]).write(tmp_path)
    assert path.name == "rfq_01_email.json"
    assert not path.read_bytes().startswith(b"\xef\xbb\xbf")


# --- stub ---------------------------------------------------------------------

def test_stub_shape():
    out = RFQDraft.stub("rfq_04_handwritten", "photo source: needs OCR or a vision model").to_output_dict()
    assert len(out["lines"]) == 1
    stub = out["lines"][0]
    assert stub["flags"] == ["stub"]
    assert stub["needs_review"] is True
    assert stub["note"] == "photo source: needs OCR or a vision model"
    assert stub["ridgeline_part_number"] is None and stub["match_method"] is None


def test_stub_requires_reason():
    with pytest.raises(ValidationError):
        RFQDraft.stub("rfq_04_handwritten", "  ")


def test_stub_must_be_single_line():
    stub_line = LineItem(line=1, as_written="entire RFQ", flags=[Flag.STUB], note="photo")
    with pytest.raises(ValidationError, match="single line"):
        RFQDraft(rfq_id="rfq_04_handwritten", lines=[stub_line, line(2)])


# --- input envelope -----------------------------------------------------------

@pytest.mark.parametrize("path,expected", [
    ("rfqs/rfq_01_email.txt", SourceType.EMAIL_TEXT),
    ("rfqs/rfq_02_clearwater.pdf", SourceType.PDF),
    ("rfqs/rfq_03_tricounty.XLSX", SourceType.XLSX),
    ("rfqs/rfq_04_handwritten.png", SourceType.IMAGE),
    ("mail.eml", SourceType.EML),
    ("weird.bin", SourceType.UNKNOWN),
])
def test_source_type_from_path(path, expected):
    assert SourceType.from_path(path) is expected


def test_rfq_input_defaults_and_extra_rejected():
    rfq = RFQInput(rfq_id="rfq_01_email", uri="rfqs/rfq_01_email.txt", source_type="email_text",
                   received_at="2026-10-05T07:42:10-07:00", raw_text="hi")
    assert rfq.tables is None and rfq.metadata == {}
    assert rfq.received_at.year == 2026
    with pytest.raises(ValidationError):
        RFQInput(rfq_id="x", uri="y", raw_bytes=b"")
    with pytest.raises(ValidationError):
        RFQInput(rfq_id="x", uri="y", source_type="docx")
