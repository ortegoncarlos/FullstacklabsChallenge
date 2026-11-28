from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ridgeline.loaders.email_loader import load_email
from ridgeline.schemas import SourceType

GOLDEN = Path(__file__).parent / "golden"


@pytest.mark.parametrize("stem", ["rfq_01_email", "rfq_05_forwarded_chain", "rfq_06_messy"])
def test_email_markdown_matches_golden(rfqs, stem):
    rfq = load_email(rfqs / f"{stem}.txt")
    assert rfq.content_markdown == (GOLDEN / f"{stem}.md").read_text(encoding="utf-8")


def test_single_email_fields(rfqs):
    rfq = load_email(rfqs / "rfq_01_email.txt")
    assert rfq.rfq_id == "rfq_01_email"
    assert rfq.source_type == SourceType.EMAIL_TEXT
    assert rfq.received_at == datetime(2026, 10, 5, 7, 42, 10, tzinfo=timezone(timedelta(hours=-7)))
    assert rfq.metadata == {
        "from": "Luis Ortega <lortega@mesafab.example>",
        "to": "quotes@ridgelinesupply.example",
        "date": "Mon, 5 Oct 2026 07:42:10 -0700",
        "subject": "RFQ - bearings, belts, bolts",
    }
    assert len(rfq.messages) == 1
    # Signature lines are kept: the LLM decides they are not items.
    assert rfq.messages[0].body.endswith("(480) 555-0142")
    assert "RL159429 x 3" in rfq.raw_text


def test_forwarded_chain_is_split_newest_first(rfqs):
    rfq = load_email(rfqs / "rfq_05_forwarded_chain.txt")
    senders = [m.sender for m in rfq.messages]
    assert senders == [
        "Nina Patel <npatel@lakeshorefoods.example>",
        "Rick Dawson <rdawson@lakeshorefoods.example>",
        "Nina Patel <npatel@lakeshorefoods.example>",
    ]
    dates = [m.date for m in rfq.messages]
    assert dates == sorted(dates, reverse=True)
    newest, amendment, original = rfq.messages
    assert newest.body == "Please quote per Rick's changes below. Thanks - Nina"
    assert "5HP" in amendment.body and "Forwarded" not in amendment.body
    assert original.subject == "motor + gaskets quote"
    assert "qty 20" in original.body
    # raw_text keeps the whole top-level body, separators included.
    assert "---------- Original message ----------" in rfq.raw_text


def test_message_without_header_block_after_separator(tmp_path):
    path = tmp_path / "chain.txt"
    path.write_text(
        "From: a@x.example\nDate: Wed, 7 Oct 2026 10:15:33 -0400\nSubject: hi\n\n"
        "see below\n\n-----Original Message-----\nno headers here, just text\n",
        encoding="utf-8",
    )
    rfq = load_email(path)
    assert len(rfq.messages) == 2
    assert rfq.messages[1].sender is None
    assert rfq.messages[1].body == "no headers here, just text"


def test_bad_date_does_not_crash(tmp_path):
    path = tmp_path / "bad.txt"
    path.write_text("From: a@x.example\nDate: someday\nSubject: hi\n\nbody\n", encoding="utf-8")
    rfq = load_email(path)
    assert rfq.received_at is None
    assert rfq.metadata["date"] == "someday"
    assert rfq.messages[0].body == "body"
