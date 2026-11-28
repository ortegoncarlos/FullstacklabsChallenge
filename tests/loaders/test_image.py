import logging
from types import SimpleNamespace

import pytest

from ridgeline.loaders.image_loader import STUB_REASON, load_image
from ridgeline.loaders.ocr import AzureReadClient, OcrLine, lines_from_result
from ridgeline.schemas import SourceType


class FakeOcr:
    def __init__(self, lines=None, error=None):
        self.lines, self.error, self.calls = lines or [], error, 0

    def read(self, data: bytes) -> list[OcrLine]:
        self.calls += 1
        assert data.startswith(b"\x89PNG")
        if self.error:
            raise self.error
        return self.lines


@pytest.fixture
def png(rfqs):
    return rfqs / "rfq_04_handwritten.png"


def test_ocr_lines_become_markdown_with_confidence(png):
    ocr = FakeOcr([OcrLine("Kowalski Machine - Ed", 0.98), OcrLine("grease - the usual", 0.875)])
    rfq = load_image(png, ocr)
    assert rfq.rfq_id == "rfq_04_handwritten"
    assert rfq.source_type == SourceType.IMAGE
    assert rfq.content_markdown == (
        "# Image RFQ (OCR)\n\n"
        "One line per OCR line, with the OCR confidence (0-1).\n\n"
        "- Kowalski Machine - Ed (confidence 0.98)\n"
        "- grease - the usual (confidence 0.88)\n"
    )
    assert rfq.raw_text == "Kowalski Machine - Ed\ngrease - the usual"
    assert rfq.metadata == {"ocr_mean_confidence": 0.93}


def assert_stub(rfq):
    assert rfq.content_markdown is None
    assert rfq.source_type == SourceType.IMAGE
    assert rfq.metadata["needs_stub"] is True
    assert rfq.metadata["stub_reason"] == STUB_REASON == "photo source: needs OCR or a vision model"


def test_no_ocr_client_gives_stub(png):
    assert_stub(load_image(png, None))


def test_ocr_failure_gives_stub_and_logs_only_the_error_type(png, caplog):
    with caplog.at_level(logging.WARNING):
        rfq = load_image(png, FakeOcr(error=RuntimeError("401 key=supersecret")))
    assert_stub(rfq)
    assert rfq.metadata["ocr_error"] == "RuntimeError"
    assert "supersecret" not in caplog.text


@pytest.mark.parametrize("lines", [[], [OcrLine("smudge", 0.2), OcrLine("??", 0.3)]])
def test_empty_or_low_confidence_ocr_gives_stub(png, lines):
    assert_stub(load_image(png, FakeOcr(lines)))


def test_line_confidence_is_mean_of_its_words():
    page = SimpleNamespace(
        lines=[
            SimpleNamespace(content="6205 bearings", spans=[SimpleNamespace(offset=0, length=13)]),
            SimpleNamespace(content="qty 4", spans=[SimpleNamespace(offset=14, length=5)]),
        ],
        words=[
            SimpleNamespace(content="6205", confidence=0.9, span=SimpleNamespace(offset=0, length=4)),
            SimpleNamespace(content="bearings", confidence=0.7, span=SimpleNamespace(offset=5, length=8)),
            SimpleNamespace(content="qty", confidence=1.0, span=SimpleNamespace(offset=14, length=3)),
            SimpleNamespace(content="4", confidence=0.5, span=SimpleNamespace(offset=18, length=1)),
        ],
    )
    lines = lines_from_result(SimpleNamespace(pages=[page]))
    assert lines == [OcrLine("6205 bearings", pytest.approx(0.8)), OcrLine("qty 4", pytest.approx(0.75))]


def test_azure_client_repr_hides_key():
    client = AzureReadClient("https://ocr.example", "supersecret")
    assert "supersecret" not in repr(client)
