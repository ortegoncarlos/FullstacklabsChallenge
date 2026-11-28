"""Excel strategy (openpyxl): every sheet as a Markdown table, keeping ALL rows.

The LLM decides which rows are items; the detected header row is only a hint.
"""

import io
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter

from ridgeline.loaders.markdown import markdown_table
from ridgeline.schemas import RFQInput, SourceType

_HEADER_WORDS = ("item", "part", "desc", "qty", "quantity", "uom", "unit")


def load_xlsx(path: str | Path) -> RFQInput:
    path = Path(path)
    # Open from bytes: openpyxl rejects paths whose extension is not .xlsx/.xlsm.
    wb = openpyxl.load_workbook(io.BytesIO(path.read_bytes()), read_only=True, data_only=True)
    out = ["# Excel RFQ", ""]
    tables = []
    try:
        for ws in wb.worksheets:
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            header_row = _header_row(rows)
            tables.append({"sheet": ws.title, "header_row": header_row, "rows": rows})
            out += [f"## Sheet: {ws.title}", ""]
            if not rows:
                out += ["(empty sheet)", ""]
                continue
            note = "All rows are kept as they appear in the sheet."
            if header_row:
                note += f" Header row (hint): row {header_row}."
            width = max(len(r) for r in rows)
            grid = [["Row", *(get_column_letter(c) for c in range(1, width + 1))]]
            grid += [[n, *r] for n, r in enumerate(rows, start=1)]
            out += [note, "", markdown_table(grid), ""]
    finally:
        wb.close()

    return RFQInput(
        rfq_id=path.stem,
        uri=str(path),
        source_type=SourceType.XLSX,
        content_markdown="\n".join(out).rstrip("\n") + "\n",
        tables=tables,
        metadata={"sheets": [t["sheet"] for t in tables]},
    )


def _header_row(rows: list[list]) -> int | None:
    """1-based number of the first row with at least two header-like cells."""
    for n, row in enumerate(rows, start=1):
        cells = [str(v).strip().lower() for v in row if isinstance(v, str)]
        if sum(any(c.startswith(w) for w in _HEADER_WORDS) for c in cells) >= 2:
            return n
    return None
