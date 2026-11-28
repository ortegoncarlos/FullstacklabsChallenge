import pytest

from ridgeline.loaders.sniff import sniff
from ridgeline.schemas import SourceType


@pytest.mark.parametrize(
    "name, expected",
    [
        ("rfq_01_email.txt", SourceType.EMAIL_TEXT),
        ("rfq_02_clearwater.pdf", SourceType.PDF),
        ("rfq_03_tricounty.xlsx", SourceType.XLSX),
        ("rfq_04_handwritten.png", SourceType.IMAGE),
        ("rfq_05_forwarded_chain.txt", SourceType.EMAIL_TEXT),
        ("rfq_06_messy.txt", SourceType.EMAIL_TEXT),
    ],
)
def test_sniffs_every_sample_by_content(rfqs, name, expected):
    assert sniff((rfqs / name).read_bytes()) == expected


@pytest.mark.parametrize(
    "data, expected",
    [
        (b"\xff\xd8\xff\xe0rest", SourceType.IMAGE),  # JPEG
        (b"II*\x00rest", SourceType.IMAGE),  # TIFF
        (b"Subject: hi\nFrom: a@b.example\n\nbody", SourceType.EMAIL_TEXT),
        (b"just some notes\nnot an email", SourceType.UNKNOWN),
        (b"", SourceType.UNKNOWN),
        (b"PK\x03\x04not really a zip", SourceType.UNKNOWN),
        (b"\x00\x01\x02binary", SourceType.UNKNOWN),
    ],
)
def test_sniff_edge_cases(data, expected):
    assert sniff(data) == expected
