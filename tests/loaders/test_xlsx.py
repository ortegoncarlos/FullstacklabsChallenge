from pathlib import Path

import openpyxl

from ridgeline.loaders.xlsx_loader import load_xlsx
from ridgeline.schemas import SourceType

GOLDEN = Path(__file__).parent / "golden"


def test_xlsx_markdown_matches_golden(rfqs):
    rfq = load_xlsx(rfqs / "rfq_03_tricounty.xlsx")
    assert rfq.content_markdown == (GOLDEN / "rfq_03_tricounty.md").read_text(encoding="utf-8")


def test_xlsx_keeps_all_rows_in_tables(rfqs):
    rfq = load_xlsx(rfqs / "rfq_03_tricounty.xlsx")
    assert rfq.rfq_id == "rfq_03_tricounty"
    assert rfq.source_type == SourceType.XLSX
    assert rfq.metadata == {"sheets": ["RFQ"]}
    (table,) = rfq.tables
    assert table["sheet"] == "RFQ"
    assert table["header_row"] == 4
    rows = table["rows"]
    assert len(rows) == 13  # title rows, blank row and the delivery note are all kept
    assert rows[6] == [None, 'same as above but 1/2"', 10, "EA", "same spec as line 2"]
    assert rows[-1][1].startswith("Deliver to Plant 2")


def test_every_sheet_rendered_and_missing_header_is_fine(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = "One"
    wb.active.append(["just a note"])
    wb.create_sheet("Two").append(["Part", "Qty"])
    path = tmp_path / "two.xlsx"
    wb.save(path)

    rfq = load_xlsx(path)
    assert rfq.metadata == {"sheets": ["One", "Two"]}
    assert "## Sheet: One" in rfq.content_markdown and "## Sheet: Two" in rfq.content_markdown
    assert [t["header_row"] for t in rfq.tables] == [None, 1]
