"""Tiny OCR interface plus the Azure Document Intelligence (prebuilt-read) implementation."""

from dataclasses import dataclass
from typing import Protocol

from ridgeline.config import Settings


@dataclass(frozen=True)
class OcrLine:
    text: str
    confidence: float


class OcrClient(Protocol):
    def read(self, data: bytes) -> list[OcrLine]: ...


class AzureReadClient:
    """Azure Document Intelligence, prebuilt-read model. The key is never stored in repr."""

    def __init__(self, endpoint: str, api_key: str):
        self._endpoint = endpoint
        self._api_key = api_key

    @classmethod
    def from_settings(cls, settings: Settings) -> "AzureReadClient":
        return cls(settings.AZ_OCR_URL, settings.AZ_OCR_APIKEY.get_secret_value())

    def __repr__(self) -> str:
        return f"AzureReadClient(endpoint={self._endpoint!r})"

    def read(self, data: bytes) -> list[OcrLine]:
        from azure.ai.documentintelligence import DocumentIntelligenceClient
        from azure.ai.documentintelligence.models import AnalyzeDocumentRequest
        from azure.core.credentials import AzureKeyCredential

        client = DocumentIntelligenceClient(self._endpoint, AzureKeyCredential(self._api_key))
        poller = client.begin_analyze_document("prebuilt-read", AnalyzeDocumentRequest(bytes_source=data))
        return lines_from_result(poller.result())


def lines_from_result(result) -> list[OcrLine]:
    """One OcrLine per OCR line; its confidence is the mean of the words inside the line's spans."""
    lines = []
    for page in result.pages or []:
        words = page.words or []
        for line in page.lines or []:
            confs = [
                w.confidence
                for w in words
                if any(s.offset <= w.span.offset < s.offset + s.length for s in line.spans)
            ]
            lines.append(OcrLine(line.content, sum(confs) / len(confs) if confs else 0.0))
    return lines
