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
    return tables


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
    re.compile(rf"^(?P<qty>\d+)\s+(?P<unit>{_UNITS})\b", re.IGNORECASE),  # "20 ea 6204-2RS"
    re.compile(r"\bqty\.?\s*(?P<qty>\d+)\s*$", re.IGNORECASE),  # "... - qty 2"
    re.compile(rf"[,-]\s*(?P<qty>\d+)\s+(?P<unit>{_UNITS})\s*$", re.IGNORECASE),  # "..., 2 boxes"
    re.compile(r"\sx\s*(?P<qty>\d+)\s*$", re.IGNORECASE),  # "RL159429 x 3"
]
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_METADATA = re.compile(r"^-\s*(from|to|cc|date|subject|sent)\s*:", re.IGNORECASE)
_SIGN_OFF = re.compile(r"^(thanks|thank you|regards|best|cheers|sent from)\b", re.IGNORECASE)


def _trivial_quantity(text: str) -> tuple[int | None, str | None]:
    for pattern in _QTY_PATTERNS:
        match = pattern.search(text)
        if match:
            return int(match["qty"]), match.groupdict().get("unit")
    return None, None


def _text_lines(markdown: str) -> list[str]:
    """Body lines: no headings, no email metadata bullets, no table rows, no blanks."""
    return [
        line.strip() for line in markdown.splitlines()
        if line.strip() and not line.lstrip().startswith(("#", "|")) and not _METADATA.match(line.strip())
    ]


def parse_text_lines(markdown: str, chain: bool = False) -> tuple[list[ExtractedLine], list[str]]:
    """One line per bullet (or per body line when there are no bullets), all flagged needs_llm."""
    body = _text_lines(markdown)
    has_bullets = any(_BULLET.match(line) for line in body)
    lines, non_items, signed_off = [], [], False
    for text in body:
        signed_off = signed_off or bool(_SIGN_OFF.match(text))
        if has_bullets:
            is_item = bool(_BULLET.match(text))
        else:
            is_item = not signed_off and not text.endswith(":")
        if not is_item:
            non_items.append(text)
            continue
        item = _BULLET.sub("", text)
        quantity, unit = _trivial_quantity(item)
        flags = [NEEDS_LLM] + ([str(Flag.AMBIGUOUS_REFERENCE)] if AMBIGUOUS.search(item) else [])
        lines.append(ExtractedLine(as_written=item, quantity=quantity, unit=unit, part_number_as_written=None,
                                   description=None, flags=flags, note=CHAIN_NOTE if chain else None))
    return lines, non_items


def rule_based_extract(markdown: str, chain: bool = False) -> ExtractionResult:
    lines, non_items = parse_tables(markdown)
    if not lines:
        lines, non_items = parse_text_lines(markdown, chain)
    return ExtractionResult(customer_hint=None, lines=lines, non_item_rows=non_items)
