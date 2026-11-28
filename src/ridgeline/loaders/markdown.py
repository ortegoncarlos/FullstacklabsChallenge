"""Small Markdown helpers shared by the loaders."""

from collections.abc import Sequence
from typing import Any


def cell(value: Any) -> str:
    """One table cell: blanks for None, no pipes or newlines that would break the row."""
    if value is None:
        return ""
    return " ".join(str(value).split("\n")).replace("|", "\\|")


def markdown_table(rows: Sequence[Sequence[Any]]) -> str:
    """Render rows as a Markdown table; the first row is the header. Short rows are padded."""
    width = max(len(r) for r in rows)
    lines = []
    for i, row in enumerate(rows):
        cells = [cell(v) for v in row] + [""] * (width - len(row))
        lines.append("| " + " | ".join(cells) + " |")
        if i == 0:
            lines.append("| " + " | ".join(["---"] * width) + " |")
    return "\n".join(lines)
