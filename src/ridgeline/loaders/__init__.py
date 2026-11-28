"""Source loaders: turn one RFQ file into an RFQInput with LLM-ready Markdown."""

import logging
from pathlib import Path

from ridgeline.config import Settings, load_settings
from ridgeline.loaders.email_loader import load_email
from ridgeline.loaders.image_loader import load_image
from ridgeline.loaders.ocr import AzureReadClient, OcrClient, OcrLine
from ridgeline.loaders.pdf_loader import load_pdf
from ridgeline.loaders.sniff import sniff
from ridgeline.loaders.xlsx_loader import load_xlsx
from ridgeline.schemas import RFQInput, SourceType

__all__ = ["AzureReadClient", "OcrClient", "OcrLine", "load", "sniff"]

logger = logging.getLogger(__name__)

_STRATEGIES = {
    SourceType.EMAIL_TEXT: load_email,
    SourceType.PDF: load_pdf,
    SourceType.XLSX: load_xlsx,
}


def load(path: str | Path, *, settings: Settings | None = None, ocr: OcrClient | None = None) -> RFQInput:
    """Load one RFQ file. The type comes from the content; failures give a stub-style RFQInput."""
    path = Path(path)
    source_type = sniff(path.read_bytes())
    try:
        if source_type == SourceType.IMAGE:
            return load_image(path, ocr if ocr is not None else _ocr_from(settings))
        if source_type in _STRATEGIES:
            return _STRATEGIES[source_type](path)
    except Exception as exc:  # a corrupt file must not stop the batch
        logger.warning("%s: %s loader failed (%s)", path.name, source_type, type(exc).__name__)
        return _stub(path, source_type, f"could not read {source_type} source", error=type(exc).__name__)
    return _stub(path, source_type, "unknown source type: no loader for this file")


def _ocr_from(settings: Settings | None) -> OcrClient | None:
    settings = settings if settings is not None else load_settings()
    return AzureReadClient.from_settings(settings) if settings.ocr_available else None


def _stub(path: Path, source_type: SourceType, reason: str, error: str | None = None) -> RFQInput:
    metadata = {"needs_stub": True, "stub_reason": reason}
    if error:
        metadata["error"] = error
    return RFQInput(rfq_id=path.stem, uri=str(path), source_type=source_type, metadata=metadata)
