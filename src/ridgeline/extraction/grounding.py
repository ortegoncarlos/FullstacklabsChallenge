"""Deterministic grounding: every extracted line must come from the source text."""

import re

from ridgeline.schemas import ExtractedLine

UNGROUNDED = "ungrounded"
AMENDED = "amended"

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def normalize_source(text: str | None) -> str:
    """Casefold, drop Markdown table pipes, collapse whitespace."""
    return " ".join((text or "").replace("|", " ").casefold().split())


def _quantity_in(text: str, quantity: int | float) -> bool:
    for token in _NUMBER.findall(text):
        try:
            if float(token.replace(",", "")) == quantity:
                return True
        except ValueError:
            continue
    return False


def is_grounded(line: ExtractedLine, source: str) -> bool:
    """``source`` must already be normalized with ``normalize_source``."""
    if not re.search(r"[a-z]", line.as_written, re.IGNORECASE):
        return False  # a bare number or symbol is not an item (e.g. a truncated answer)
    if normalize_source(line.as_written) not in source:
        return False
    if line.part_number_as_written and normalize_source(line.part_number_as_written) not in source:
        return False
    if line.quantity is not None and AMENDED not in line.flags:
        return _quantity_in(line.as_written, line.quantity)
    return True


def check_grounding(lines: list[ExtractedLine], markdown: str | None) -> list[ExtractedLine]:
    """Copies of ``lines`` with ``ungrounded`` added where needed (lines are never dropped)."""
    source = normalize_source(markdown)
    out = []
    for line in lines:
        if UNGROUNDED not in line.flags and not is_grounded(line, source):
            line = line.model_copy(update={"flags": [*line.flags, UNGROUNDED]})
        out.append(line)
    return out
