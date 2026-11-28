from pathlib import Path

from ridgeline.loaders.markdown import markdown_table
from ridgeline.loaders.pdf_loader import load_pdf
from ridgeline.schemas import SourceType

GOLDEN = Path(__file__).parent / "golden"


def test_markdown_table_escapes_and_blanks():
    md = markdown_table([["a", "b|c"], [None, "two\nlines"], [3]])
    assert md == "| a | b\\|c |\n| --- | --- |\n|  | two lines |\n| 3 |  |"


def test_pdf_markdown_matches_golden(rfqs):
    rfq = load_pdf(rfqs / "rfq_02_clearwater.pdf")
    assert rfq.content_markdown == (GOLDEN / "rfq_02_clearwater.md").read_text(encoding="utf-8")


def test_pdf_fields(rfqs):
    rfq = load_pdf(rfqs / "rfq_02_clearwater.pdf")
    assert rfq.rfq_id == "rfq_02_clearwater"
    assert rfq.source_type == SourceType.PDF
    assert rfq.metadata == {"pages": 1}
    assert len(rfq.tables) == 1
    table = rfq.tables[0]
    assert table["page"] == 1
    assert table["rows"][0] == ["Line", "Supplier Part #", "Description", "Qty", "UOM"]
    assert len(table["rows"]) == 7
    assert "kellis@clearwaterbottling.example" in rfq.raw_text
