"""Email strategy: RFC 822 text (.txt / .eml) -> one Markdown section per message, newest first."""

import email
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

from ridgeline.schemas import EmailMessage, RFQInput, SourceType

# "---------- Forwarded message ----------", "-----Original Message-----", ...
_SEPARATOR = re.compile(r"^\s*-{2,}\s*(?:forwarded|original) message\s*-{2,}\s*$", re.IGNORECASE | re.MULTILINE)
_TOP_HEADERS = ("from", "to", "date", "subject")


def load_email(path: str | Path) -> RFQInput:
    path = Path(path)
    # compat32 (the default) keeps header values exactly as written in the file.
    msg = email.message_from_bytes(path.read_bytes())
    headers = {name: str(msg[name]) for name in _TOP_HEADERS if msg[name] is not None}
    body = _body_text(msg)

    chunks = _SEPARATOR.split(body)
    messages = [_message(headers.get("from"), headers.get("date"), headers.get("subject"), chunks[0])]
    raw_dates = [headers.get("date")]
    for chunk in chunks[1:]:
        quoted = email.message_from_string(chunk.lstrip("\n"))
        if quoted.defects or not quoted.keys():  # no header block: the whole chunk is the body
            messages.append(_message(None, None, None, chunk))
            raw_dates.append(None)
        else:
            messages.append(_message(quoted["from"], quoted["date"], quoted["subject"], quoted.get_payload()))
            raw_dates.append(quoted["date"])

    return RFQInput(
        rfq_id=path.stem,
        uri=str(path),
        received_at=_parse_date(headers.get("date")),
        source_type=SourceType.EMAIL_TEXT,
        content_markdown=_markdown(headers, messages, raw_dates),
        raw_text=body.strip(),
        messages=messages,
        metadata=headers,
    )


def _body_text(msg) -> str:
    """The first text/plain part, decoded."""
    for part in msg.walk():
        if part.get_content_type() == "text/plain":
            payload = part.get_payload(decode=True) or b""
            return payload.decode(part.get_content_charset() or "utf-8", errors="replace")
    return ""


def _message(sender, date, subject, body: str) -> EmailMessage:
    return EmailMessage(
        sender=str(sender) if sender else None,
        date=_parse_date(date),
        subject=str(subject) if subject else None,
        body=body.strip(),
    )


def _parse_date(value) -> datetime | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(str(value))
    except (TypeError, ValueError):
        return None


def _markdown(headers: dict, messages: list[EmailMessage], raw_dates: list) -> str:
    out = ["# Email RFQ", ""]
    out += [f"- {name.capitalize()}: {headers[name]}" for name in _TOP_HEADERS if name in headers]
    out.append("")
    if len(messages) > 1:
        out += ["Messages are listed newest first; a later message may amend an earlier one.", ""]
    total = len(messages)
    for i, (m, raw_date) in enumerate(zip(messages, raw_dates), start=1):
        tag = " (newest)" if total > 1 and i == 1 else " (oldest)" if total > 1 and i == total else ""
        out += [f"## Message {i} of {total}{tag}", ""]
        meta = [("From", m.sender), ("Date", raw_date), ("Subject", m.subject)]
        lines = [f"- {k}: {v}" for k, v in meta if v]
        if lines:
            out += lines + [""]
        out += [m.body, ""]
    return "\n".join(out).rstrip("\n") + "\n"
