"""Live Azure OCR check. Runs only with RIDGELINE_LIVE_OCR=1; never prints secrets."""

import os

import pytest

from ridgeline.config import load_settings
from ridgeline.loaders import load

ENV_FILE = "/workspaces/FullstacklabsChallenge/.env"

pytestmark = pytest.mark.skipif(os.environ.get("RIDGELINE_LIVE_OCR") != "1", reason="set RIDGELINE_LIVE_OCR=1")


def test_live_ocr_reads_the_handwritten_photo(rfqs):
    settings = load_settings(ENV_FILE)
    if not settings.ocr_available:
        pytest.skip("AZ_OCR_APIKEY / AZ_OCR_URL not configured")
    rfq = load(rfqs / "rfq_04_handwritten.png", settings=settings)
    assert rfq.content_markdown, rfq.metadata
    assert "kowalski" in rfq.content_markdown.lower()
