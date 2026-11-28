"""PDF strategy (pdfplumber): page text plus every detected table as a Markdown table."""

from pathlib import Path

import pdfplumber

from ridgeline.loaders.markdown import markdown_table
from ridgeline.schemas import RFQInput, SourceType


def load_pdf(path: str | Path) -> RFQInput:
    path = Path(path)
    out = ["# PDF RFQ", ""]
    texts, tables = [], []
    with pdfplumber.open(path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            texts.append(text)
            out += [f"## Page {page_no}", ""]
            if text:
                out += ["### Text", "", text, ""]
            for rows in page.extract_tables():
                if not rows:
                    continue
                tables.append({"page": page_no, "rows": rows})
                out += [f"### Table {len(tables)}", "", markdown_table(rows), ""]
        page_count = len(pdf.pages)

    return RFQInput(
        rfq_id=path.stem,
        uri=str(path),
        source_type=SourceType.PDF,
        content_markdown="\n".join(out).rstrip("\n") + "\n",
        raw_text="\n\n".join(t for t in texts if t),
        tables=tables,
        metadata={"pages": page_count},
    )
