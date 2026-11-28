"""Input envelope: one RFQ as it arrived, before extraction."""

from datetime import datetime
from enum import StrEnum
from pathlib import PurePath
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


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


class RFQInput(BaseModel):
    """What the loaders hand to extraction. Text/tables are filled by the loader."""

    model_config = ConfigDict(extra="forbid")

    rfq_id: str = Field(min_length=1)
    uri: str = Field(min_length=1, description="Source path or URI")
    received_at: datetime | None = None
    source_type: SourceType = SourceType.UNKNOWN
    raw_text: str | None = None
    tables: list[list[Any]] | None = Field(default=None, description="Table rows, e.g. from PDF/XLSX")
    metadata: dict[str, Any] = Field(default_factory=dict)
