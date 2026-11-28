"""Image strategy: OCR text, one Markdown line per OCR line with its confidence.

No OCR, an OCR error, no text or low confidence -> a stub-style RFQInput (content_markdown=None).
"""

import logging
from pathlib import Path

from ridgeline.loaders.ocr import OcrClient
from ridgeline.schemas import RFQInput, SourceType

logger = logging.getLogger(__name__)

STUB_REASON = "photo source: needs OCR or a vision model"
MIN_MEAN_CONFIDENCE = 0.5


def load_image(path: str | Path, ocr: OcrClient | None, min_confidence: float = MIN_MEAN_CONFIDENCE) -> RFQInput:
    path = Path(path)
    base = {"rfq_id": path.stem, "uri": str(path), "source_type": SourceType.IMAGE}
    stub = {"needs_stub": True, "stub_reason": STUB_REASON}
    if ocr is None:
        return RFQInput(**base, metadata=stub)
    try:
        lines = ocr.read(path.read_bytes())
    except Exception as exc:  # any OCR failure degrades to a stub, never a crash
        # Log only the error type: messages from HTTP clients can echo request details.
        logger.warning("%s: OCR failed (%s), returning stub", path.name, type(exc).__name__)
        return RFQInput(**base, metadata={**stub, "ocr_error": type(exc).__name__})

    mean = round(sum(l.confidence for l in lines) / len(lines), 2) if lines else 0.0
    if not lines or mean < min_confidence:
        return RFQInput(**base, metadata={**stub, "ocr_mean_confidence": mean})

    md = ["# Image RFQ (OCR)", "", "One line per OCR line, with the OCR confidence (0-1).", ""]
    md += [f"- {l.text} (confidence {l.confidence:.2f})" for l in lines]
    return RFQInput(
        **base,
        content_markdown="\n".join(md) + "\n",
        raw_text="\n".join(l.text for l in lines),
        metadata={"ocr_mean_confidence": mean},
    )
