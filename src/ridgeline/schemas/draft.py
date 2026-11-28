"""Output models: the draft a quote specialist reviews.

The shape mirrors check_submission.py exactly (TOP_LEVEL_KEYS, LINE_REQUIRED,
LINE_OPTIONAL, MATCH_METHODS and the stub rules). There are no price fields.

Rule: bad or ambiguous raw values are never guessed. They become null plus a
flag, and any flagged / unmatched / low-confidence line has needs_review=True.
"""

import json
import math
import re
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictFloat,
    StrictInt,
    field_validator,
    model_validator,
)

# Lines below this confidence must be reviewed. The pipeline may use a stricter
# value from config (MATCH_THRESHOLD); this is the floor the model enforces.
REVIEW_THRESHOLD = 0.8


class MatchMethod(StrEnum):
    RIDGELINE_PART_NUMBER = "ridgeline_part_number"
    CROSS_REFERENCE = "cross_reference"
    DESCRIPTION = "description"
    LLM = "llm"


class Flag(StrEnum):
    """Common flags. Flags are free strings in the output; use these when they fit."""

    STUB = "stub"
    UNPARSEABLE_QUANTITY = "unparseable_quantity"
    MISSING_QUANTITY = "missing_quantity"
    MISSING_UNIT = "missing_unit"
    UNKNOWN_PART = "unknown_part"
    LOW_CONFIDENCE = "low_confidence"
    MULTIPLE_CANDIDATES = "multiple_candidates"
    DISCONTINUED_REPLACED = "discontinued_replaced"
    CROSS_REF_NOTE = "cross_ref_note"
    UNKNOWN_CUSTOMER = "unknown_customer"
    AMBIGUOUS_REFERENCE = "ambiguous_reference"


_NUMBER_RE = re.compile(r"^\s*\d+(?:\.\d+)?\s*$")


def parse_quantity(raw: Any) -> tuple[int | float | None, list[str]]:
    """Return (quantity, flags). Only plain numbers are accepted; nothing is guessed."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, [Flag.MISSING_QUANTITY]
    if isinstance(raw, bool):
        return None, [Flag.UNPARSEABLE_QUANTITY]
    if isinstance(raw, str):
        if not _NUMBER_RE.match(raw.replace(",", "")):
            return None, [Flag.UNPARSEABLE_QUANTITY]
        raw = float(raw.replace(",", ""))
    if isinstance(raw, (int, float)):
        if not math.isfinite(raw) or raw <= 0:
            return None, [Flag.UNPARSEABLE_QUANTITY]
        return (int(raw) if float(raw).is_integer() else float(raw)), []
    return None, [Flag.UNPARSEABLE_QUANTITY]


def _dedupe(flags) -> list[str]:
    return list(dict.fromkeys(str(f) for f in flags))


class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    line: StrictInt = Field(ge=1)
    as_written: str = Field(min_length=1)
    quantity: StrictInt | StrictFloat | None = None
    unit: str | None = None
    ridgeline_part_number: str | None = None
    match_method: MatchMethod | None = None
    confidence: StrictInt | StrictFloat | None = Field(default=None, ge=0, le=1)
    # Leave as None to have it computed; an explicit False on a line that needs
    # review is rejected.
    needs_review: bool | None = None
    flags: list[str] = Field(default_factory=list)
    note: str | None = None

    @field_validator("as_written")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("as_written must not be blank")
        return v

    @field_validator("flags")
    @classmethod
    def _clean_flags(cls, v: list[str]) -> list[str]:
        if any(not f.strip() for f in v):
            raise ValueError("flags must be non-empty strings")
        return _dedupe(v)

    @model_validator(mode="after")
    def _check_invariants(self) -> Self:
        if self.match_method is not None and self.ridgeline_part_number is None:
            raise ValueError("match_method set but ridgeline_part_number is null")
        if self.ridgeline_part_number is not None and self.match_method is None:
            raise ValueError("ridgeline_part_number set but match_method is null")
        must_review = self.requires_review()
        if self.needs_review is None:
            self.needs_review = must_review
        elif must_review and not self.needs_review:
            raise ValueError("needs_review must be true for flagged, unmatched or low-confidence lines")
        return self

    def requires_review(self) -> bool:
        return (
            bool(self.flags)
            or self.ridgeline_part_number is None
            or self.confidence is None
            or self.confidence < REVIEW_THRESHOLD
        )

    @classmethod
    def build(
        cls,
        line: int,
        as_written: str,
        quantity: Any = None,
        unit: str | None = None,
        ridgeline_part_number: str | None = None,
        match_method: MatchMethod | str | None = None,
        confidence: float | None = None,
        flags=(),
        note: str | None = None,
        threshold: float = REVIEW_THRESHOLD,
    ) -> "LineItem":
        """Build a line from raw extracted values, flagging instead of guessing.

        - quantity: raw value; non-numeric -> null + unparseable_quantity
        - unit: blank -> null + missing_unit
        - no part number -> unknown_part, confidence 0.0
        - confidence below threshold -> low_confidence
        """
        flags = list(flags)
        qty, qty_flags = parse_quantity(quantity)
        flags += qty_flags
        unit = unit.strip() if isinstance(unit, str) and unit.strip() else None
        if unit is None:
            flags.append(Flag.MISSING_UNIT)
        if not ridgeline_part_number:
            ridgeline_part_number, match_method = None, None
            confidence = 0.0
            flags.append(Flag.UNKNOWN_PART)
        elif confidence is None or confidence < threshold:
            flags.append(Flag.LOW_CONFIDENCE)
        return cls(
            line=line,
            as_written=as_written,
            quantity=qty,
            unit=unit,
            ridgeline_part_number=ridgeline_part_number,
            match_method=match_method,
            confidence=confidence,
            needs_review=True if flags else None,
            flags=_dedupe(flags),
            note=note,
        )

    def to_output_dict(self) -> dict[str, Any]:
        data = self.model_dump(mode="json")
        if data["note"] is None:
            del data["note"]
        return data


class RFQDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rfq_id: str = Field(min_length=1)
    customer_id: str | None = None
    customer_name: str | None = None
    lines: list[LineItem] = Field(min_length=1)
    non_item_rows: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_lines(self) -> Self:
        for i, item in enumerate(self.lines, 1):
            if item.line != i:
                raise ValueError(f"line numbers must be 1, 2, 3...; got {item.line} at position {i}")
        stubs = [item for item in self.lines if Flag.STUB in item.flags]
        if stubs and (len(self.lines) != 1 or not (stubs[0].note or "").strip()):
            raise ValueError("a stub draft has a single line with the reason in note")
        return self

    @classmethod
    def stub(
        cls,
        rfq_id: str,
        reason: str,
        as_written: str = "entire RFQ",
        customer_id: str | None = None,
        customer_name: str | None = None,
    ) -> "RFQDraft":
        """A whole-RFQ stub: one line flagged "stub", needs_review, reason in note."""
        line = LineItem(
            line=1,
            as_written=as_written,
            confidence=0.0,
            needs_review=True,
            flags=[Flag.STUB],
            note=reason,
        )
        return cls(rfq_id=rfq_id, customer_id=customer_id, customer_name=customer_name, lines=[line])

    def to_output_dict(self) -> dict[str, Any]:
        return {
            "rfq_id": self.rfq_id,
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "lines": [item.to_output_dict() for item in self.lines],
            "non_item_rows": list(self.non_item_rows),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_output_dict(), indent=2, ensure_ascii=False) + "\n"

    def write(self, directory: str | Path) -> Path:
        """Write <directory>/<rfq_id>.json (UTF-8, no BOM) and return the path."""
        path = Path(directory) / f"{self.rfq_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_json(), encoding="utf-8")
        return path
