"""Input envelope: one RFQ as it arrived, before extraction."""

from datetime import datetime
from enum import StrEnum
from pathlib import PurePath
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceType(StrEnum):
    EMAIL_TEXT = "email_text"
    EML = "eml"
    PDF = "pdf"
    XLSX = "xlsx"
    IMAGE = "image"
    UNKNOWN = "unknown"

    @classmethod
    def from_path(cls, path: str) -> "SourceType":
        """Best guess from the file extension; anything unexpected is UNKNOWN."""
        suffix = PurePath(path).suffix.lower()
        return _SUFFIXES.get(suffix, cls.UNKNOWN)


_SUFFIXES = {
    ".txt": SourceType.EMAIL_TEXT,
    ".eml": SourceType.EML,
    ".pdf": SourceType.PDF,
    ".xlsx": SourceType.XLSX,
    ".xlsm": SourceType.XLSX,
    ".png": SourceType.IMAGE,
    ".jpg": SourceType.IMAGE,
    ".jpeg": SourceType.IMAGE,
    ".tif": SourceType.IMAGE,
    ".tiff": SourceType.IMAGE,
}


class EmailMessage(BaseModel):
    """One message of an email (or of a forwarded chain)."""

    model_config = ConfigDict(extra="forbid")

    sender: str | None = None
    date: datetime | None = None
    subject: str | None = None
    body: str


class RFQInput(BaseModel):
    """What the loaders hand to extraction; content_markdown is what the LLM reads."""

    model_config = ConfigDict(extra="forbid")

    rfq_id: str = Field(min_length=1)
    uri: str = Field(min_length=1, description="Source path or URI")
    received_at: datetime | None = None
    source_type: SourceType = SourceType.UNKNOWN
    # Primary field for downstream consumers: the loader's LLM-ready Markdown
    # rendering of the source. raw_text, tables and messages are optional extras.
    content_markdown: str | None = None
    raw_text: str | None = None
    tables: list[list[Any] | dict[str, Any]] | None = Field(
        default=None,
        description="Table rows (e.g. from PDF/XLSX): plain lists, or dicts keyed by header (keeps a notes column)",
    )
    messages: list[EmailMessage] = Field(
        default_factory=list,
        description="Every message of an email chain, newest first (later messages may amend earlier ones)",
    )
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _newest_first(self) -> Self:
        dates = [m.date for m in self.messages if m.date is not None]
        for newer, older in zip(dates, dates[1:]):
            try:
                out_of_order = newer < older
            except TypeError:  # naive vs aware dates can't be compared; trust the loader
                continue
            if out_of_order:
                raise ValueError("messages must be ordered newest first")
        return self
