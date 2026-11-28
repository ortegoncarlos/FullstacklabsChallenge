"""Rule-based extraction used when no LLM is available.

Markdown tables (PDF/Excel) are parsed by their header row. Anything else is
left to ``parse_text_lines``, which only splits lines and flags them.
"""

import re

from ridgeline.schemas import ExtractedLine, ExtractionResult, Flag, parse_quantity

AMBIGUOUS = re.compile(r"same as (above|before|last)|the usual|as usual|last order|as before", re.IGNORECASE)
_SEPARATOR = re.compile(r"^:?-{3,}:?$")

# role -> test on the lowercased header cell
_ROLES = {
    "qty": lambda h: h.startswith(("qty", "quantity")),
    "unit": lambda h: h in {"uom", "u/m", "unit", "units"},
    "part": lambda h: "part" in h or h.startswith(("item #", "item no", "sku", "p/n")),
    "desc": lambda h: h.startswith("desc"),
    "notes": lambda h: h.startswith(("note", "comment")),
}


def _tables(markdown: str) -> list[list[list[str]]]:
    """Every Markdown table as a list of rows (separator rows dropped)."""
    tables, current = [], []
    for raw in markdown.splitlines():
        line = raw.strip()
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(_SEPARATOR.match(c) for c in cells):
                current.append(cells)
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return [_drop_grid(t) for t in tables]


_COLUMN_LETTER = re.compile(r"^[A-Z]{1,3}$")


def _drop_grid(rows: list[list[str]]) -> list[list[str]]:
    """Remove a spreadsheet grid (``| Row | A | B |`` header + row-number column), keeping the cells."""
    head = rows[0]
    if head and head[0] == "Row" and all(_COLUMN_LETTER.match(c) for c in head[1:]):
        return [row[1:] for row in rows[1:]]
    return rows


def _header_roles(row: list[str]) -> dict[str, int] | None:
    roles = {}
    for i, cell in enumerate(row):
        for role, test in _ROLES.items():
            if role not in roles and test(cell.lower()):
                roles[role] = i
                break
    return roles if "qty" in roles and ("part" in roles or "desc" in roles) else None


def _row_to_line(row: list[str], roles: dict[str, int]) -> ExtractedLine | None:
    def cell(role):
        i = roles.get(role)
        return row[i] if i is not None and i < len(row) and row[i] else None

    part, desc, qty_raw, unit = cell("part"), cell("desc"), cell("qty"), cell("unit")
    if not (part or qty_raw) or not (part or desc):
        return None  # a note or blank row, not an item
    quantity, flags = parse_quantity(qty_raw)
    if unit is None:
        flags.append(Flag.MISSING_UNIT)
    if desc and AMBIGUOUS.search(desc):
        flags.append(Flag.AMBIGUOUS_REFERENCE)
    item_columns = sorted(roles[r] for r in ("part", "desc", "qty", "unit") if r in roles)
    as_written = " ".join(row[i] for i in item_columns if i < len(row) and row[i])
    return ExtractedLine(as_written=as_written, quantity=quantity, unit=unit, part_number_as_written=part,
                         description=desc, flags=[str(f) for f in flags], note=cell("notes"))


def parse_tables(markdown: str) -> tuple[list[ExtractedLine], list[str]]:
    """(lines, non_item_rows) from every Markdown table that has a recognizable header."""
    lines, non_items = [], []
    for rows in _tables(markdown):
        roles, table_lines, table_non_items = None, [], []
        for row in rows:
            text = " ".join(c for c in row if c)
            if roles is None:
                roles = _header_roles(row)
                if roles is None and text:
                    table_non_items.append(text)  # title rows above the header
                continue
            line = _row_to_line(row, roles)
            if line is not None:
                table_lines.append(line)
            elif text:
                table_non_items.append(text)
        if roles is not None:  # a table without a recognizable header is ignored
            lines += table_lines
            non_items += table_non_items
    return lines, non_items


NEEDS_LLM = "needs_llm"
CHAIN_NOTE = "email chain: newer messages may change this line; not applied without the LLM"

_UNITS = r"ea|each|pcs?|pieces?|box(?:es)?|bx|cases?|cs|pr|pairs?|pails?|ft|rolls?"
# Only these shapes count as a trivially parseable quantity.
_QTY_PATTERNS = [
    re.compile(rf"^(?P<qty>\d+)\s+(?P<unit>{_UNITS})\b\s*", re.IGNORECASE),  # "20 ea 6204-2RS"
    re.compile(r"[\s,-]*\bqty\.?\s*(?P<qty>\d+)\s*$", re.IGNORECASE),  # "... - qty 2"
    re.compile(rf"\s*[,-]\s*(?P<qty>\d+)\s+(?P<unit>{_UNITS})\s*$", re.IGNORECASE),  # "..., 2 boxes"
    re.compile(rf"\s+x\s*(?P<qty>\d+)(?:\s+(?P<unit>{_UNITS}))?\s*$", re.IGNORECASE),  # "x 3", "x 2 bx"
]
_BULLET = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+")
_METADATA = re.compile(r"^-\s*(from|to|cc|date|subject|sent)\s*:", re.IGNORECASE)
# Notes the loaders (#3) write for the reader; not RFQ text.
_LOADER_NOTE = re.compile(r"^(messages are listed newest first|all rows are kept as they appear)", re.IGNORECASE)
_SIGN_OFF = re.compile(r"^(thanks|thank you|thx|regards|best|cheers|sent from)\b", re.IGNORECASE)
_OCR_CONFIDENCE = re.compile(r"\s*\(confidence\s+[\d.]+\)\s*$", re.IGNORECASE)


def strip_ocr_confidence(text: str | None) -> str | None:
    """Drop the loader's OCR "(confidence 0.92)" annotation; it is not RFQ text."""
    return _OCR_CONFIDENCE.sub("", text) if text else text


def _trivial_quantity(text: str) -> tuple[int | None, str | None, str]:
    """(quantity, unit, description without the qty/unit part), or (None, None, text)."""
    for pattern in _QTY_PATTERNS:
        match = pattern.search(text)
        if match:
            description = (text[:match.start()] + text[match.end():]).strip()
            return int(match["qty"]), match.groupdict().get("unit"), description
    return None, None, text


def _text_lines(markdown: str) -> list[str]:
    """Body lines: no headings, email metadata bullets, loader notes, table rows or blanks."""
    stripped = (line.strip() for line in markdown.splitlines())
    return [
        strip_ocr_confidence(line) for line in stripped
        if line and not line.startswith(("#", "|")) and not _METADATA.match(line) and not _LOADER_NOTE.match(line)
    ]


def parse_text_lines(markdown: str, chain: bool = False) -> tuple[list[ExtractedLine], list[str]]:
    """One line per bullet (or per body line when there are no bullets), all flagged needs_llm."""
    body = _text_lines(markdown)
    has_bullets = any(_BULLET.match(line) for line in body)
    lines, non_items, signed_off = [], [], False
    for text in body:
        item = _BULLET.sub("", text)
        signed_off = signed_off or bool(_SIGN_OFF.match(item))
        if signed_off:
            is_item = False
        elif has_bullets:
            is_item = bool(_BULLET.match(text))
        else:
            is_item = not text.endswith(":")
        if not is_item:
            non_items.append(item if has_bullets else text)
            continue
        quantity, unit, description = _trivial_quantity(item)
        flags = [NEEDS_LLM] + ([str(Flag.AMBIGUOUS_REFERENCE)] if AMBIGUOUS.search(item) else [])
        lines.append(ExtractedLine(as_written=item, quantity=quantity, unit=unit, part_number_as_written=None,
                                   description=description, flags=flags, note=CHAIN_NOTE if chain else None))
    return lines, non_items


def rule_based_extract(markdown: str, chain: bool = False) -> ExtractionResult:
    lines, non_items = parse_tables(markdown)
    if not lines:
        lines, non_items = parse_text_lines(markdown, chain)
    return ExtractionResult(customer_hint=None, lines=lines, non_item_rows=non_items)
