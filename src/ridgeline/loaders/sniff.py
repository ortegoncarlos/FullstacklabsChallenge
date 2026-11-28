"""Detect the source type from the file's bytes, never from its extension."""

import io
import re
import zipfile

from ridgeline.schemas import SourceType

_IMAGE_MAGIC = (
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",  # JPEG
    b"II*\x00",  # TIFF little-endian
    b"MM\x00*",  # TIFF big-endian
)
# An RFC 822 header line: "Name: value".
_HEADER_LINE = re.compile(r"^[A-Za-z][A-Za-z0-9-]*:[ \t]?.*$")
_EMAIL_HEADERS = {"from", "to", "date", "subject"}


def sniff(data: bytes) -> SourceType:
    if data.startswith(b"%PDF"):
        return SourceType.PDF
    if data.startswith(_IMAGE_MAGIC):
        return SourceType.IMAGE
    if data.startswith(b"PK\x03\x04"):
        return SourceType.XLSX if _is_xlsx(data) else SourceType.UNKNOWN
    if _looks_like_email(data):
        return SourceType.EMAIL_TEXT
    return SourceType.UNKNOWN


def _is_xlsx(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            return any(name.startswith("xl/") for name in zf.namelist())
    except zipfile.BadZipFile:
        return False


def _looks_like_email(data: bytes) -> bool:
    """True when the text starts with a header block holding From plus another email header."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    names = set()
    for line in text.splitlines():
        if not line.strip():
            break
        if line[0] in " \t":  # folded continuation of the previous header
            continue
        if not _HEADER_LINE.match(line):
            return False
        names.add(line.split(":", 1)[0].lower())
    return "from" in names and len(names & _EMAIL_HEADERS) >= 2
