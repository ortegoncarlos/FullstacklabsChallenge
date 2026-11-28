import shutil

import pytest

from ridgeline.config import load_settings
from ridgeline.loaders import load
from ridgeline.loaders.ocr import AzureReadClient, OcrLine
from ridgeline.schemas import SourceType

NO_OCR = load_settings(None, environ={})


@pytest.mark.parametrize(
    "name, expected",
    [
        ("rfq_01_email.txt", SourceType.EMAIL_TEXT),
        ("rfq_02_clearwater.pdf", SourceType.PDF),
        ("rfq_03_tricounty.xlsx", SourceType.XLSX),
        ("rfq_05_forwarded_chain.txt", SourceType.EMAIL_TEXT),
        ("rfq_06_messy.txt", SourceType.EMAIL_TEXT),
    ],
)
def test_load_dispatches_by_content(rfqs, name, expected):
    rfq = load(rfqs / name, settings=NO_OCR)
    assert rfq.source_type == expected
    assert rfq.rfq_id == (rfqs / name).stem
    assert rfq.content_markdown


def test_extension_is_ignored(rfqs, tmp_path):
    fake = tmp_path / "looks_like_text.txt"
    shutil.copy(rfqs / "rfq_02_clearwater.pdf", fake)
    rfq = load(fake, settings=NO_OCR)
    assert rfq.source_type == SourceType.PDF
    assert rfq.rfq_id == "looks_like_text"


def test_image_without_ocr_settings_is_a_stub(rfqs):
    rfq = load(rfqs / "rfq_04_handwritten.png", settings=NO_OCR)
    assert rfq.source_type == SourceType.IMAGE
    assert rfq.content_markdown is None
    assert rfq.metadata["needs_stub"] is True


def test_injected_ocr_client_is_used(rfqs):
    class Fake:
        def read(self, data):
            return [OcrLine("hex bolts x 50", 0.9)]

    rfq = load(rfqs / "rfq_04_handwritten.png", ocr=Fake())
    assert rfq.content_markdown.endswith("- hex bolts x 50 (confidence 0.90)\n")


def test_ocr_settings_build_the_azure_client(rfqs, monkeypatch):
    seen = []
    monkeypatch.setattr(AzureReadClient, "read", lambda self, data: seen.append(self) or [OcrLine("x", 0.9)])
    settings = load_settings(None, environ={"AZ_OCR_APIKEY": "k", "AZ_OCR_URL": "https://ocr.example"})
    rfq = load(rfqs / "rfq_04_handwritten.png", settings=settings)
    assert isinstance(seen[0], AzureReadClient)
    assert rfq.content_markdown


def test_unknown_type_is_a_stub_not_a_crash(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("call Bob about the bearings", encoding="utf-8")
    rfq = load(path, settings=NO_OCR)
    assert rfq.source_type == SourceType.UNKNOWN
    assert rfq.content_markdown is None
    assert rfq.metadata == {"needs_stub": True, "stub_reason": "unknown source type: no loader for this file"}


def test_corrupt_file_is_a_stub_not_a_crash(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4 garbage")
    rfq = load(path, settings=NO_OCR)
    assert rfq.source_type == SourceType.PDF
    assert rfq.content_markdown is None
    assert rfq.metadata["needs_stub"] is True
    assert rfq.metadata["stub_reason"] == "could not read pdf source"


@pytest.mark.parametrize(
    "name, renamed",
    [
        ("rfq_03_tricounty.xlsx", "renamed.txt"),
        ("rfq_02_clearwater.pdf", "renamed.dat"),
        ("rfq_05_forwarded_chain.txt", "renamed.dat"),
    ],
)
def test_renamed_file_loads_like_the_original(rfqs, tmp_path, name, renamed):
    original = load(rfqs / name, settings=NO_OCR)
    copy = tmp_path / renamed
    shutil.copy(rfqs / name, copy)
    rfq = load(copy, settings=NO_OCR)
    assert rfq.metadata.get("needs_stub") is None, rfq.metadata
    assert rfq.source_type == original.source_type
    assert rfq.content_markdown == original.content_markdown
