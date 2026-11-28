"""LLM extraction output: lines as the customer wrote them, before matching.

Used as the JSON schema for structured output, so every field is required
(nullable fields must be answered with an explicit null) and extra fields are
forbidden. No price fields. Matching to Ridgeline part numbers happens later.
"""

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt


class ExtractedLine(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    as_written: str = Field(min_length=1, description="The line exactly as written in the RFQ")
    quantity: StrictInt | StrictFloat | None = Field(
        description="Numeric quantity, or null if missing/unclear (then add a flag)")
    unit: str | None = Field(description="Unit as written (ea, box, case...), or null")
    part_number_as_written: str | None = Field(
        description="Any part number in the line (Ridgeline or competitor), copied verbatim, or null")
    description: str | None = Field(description="Product description from the line, or null")
    flags: list[str] = Field(description="Problems found, e.g. unparseable_quantity, missing_unit")
    note: str | None = Field(description="Short note for the reviewer, or null")


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_hint: str | None = Field(description="Customer company name as found in the RFQ, or null")
    lines: list[ExtractedLine]
    non_item_rows: list[str] = Field(description="Rows that are not items (totals, notes, signatures)")
