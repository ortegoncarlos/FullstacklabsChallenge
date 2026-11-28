from datetime import datetime

import pytest
from pydantic import ValidationError

from ridgeline.schemas import EmailMessage, RFQInput


def msg(date, body="b", **kw):
    return EmailMessage(date=date, body=body, **kw)


def test_email_message_fields():
    m = EmailMessage(sender="Pat <pat@example.com>", date="2026-10-06T09:00:00-05:00",
                     subject="FW: RFQ", body="make it 30 instead of 20")
    assert m.date == datetime.fromisoformat("2026-10-06T09:00:00-05:00")
    assert EmailMessage(body="only body").sender is None


@pytest.mark.parametrize("bad", [{}, {"body": "x", "cc": "y"}, {"body": None}])
def test_email_message_rejects_bad_input(bad):
    with pytest.raises(ValidationError):
        EmailMessage(**bad)


def test_messages_default_empty():
    assert RFQInput(rfq_id="x", uri="y").messages == []


def test_messages_newest_first_accepted():
    newer = msg("2026-10-06T09:00:00+00:00", body="amendment")
    older = msg("2026-10-05T09:00:00+00:00", body="original")
    rfq = RFQInput(rfq_id="rfq_05_forwarded_chain", uri="rfqs/rfq_05_forwarded_chain.txt",
                   messages=[newer, older])
    assert [m.body for m in rfq.messages] == ["amendment", "original"]


def test_messages_oldest_first_rejected():
    newer = msg("2026-10-06T09:00:00+00:00")
    older = msg("2026-10-05T09:00:00+00:00")
    with pytest.raises(ValidationError, match="newest first"):
        RFQInput(rfq_id="x", uri="y", messages=[older, newer])


def test_messages_with_unknown_dates_are_not_reordered_or_rejected():
    # Undated messages can't be compared; keep the loader's order.
    rfq = RFQInput(rfq_id="x", uri="y", messages=[msg(None, body="a"), msg("2026-10-05T09:00:00+00:00", body="b")])
    assert [m.body for m in rfq.messages] == ["a", "b"]


def test_tables_accept_list_rows_and_header_keyed_rows():
    rfq = RFQInput(rfq_id="rfq_03_tricounty", uri="rfqs/rfq_03_tricounty.xlsx", tables=[
        ["Qty", "Part", "Notes"],
        [5, "APX-VB-B55", None],
        {"Qty": 5, "Part": "APX-VB-B55", "Notes": "rush"},
    ])
    assert rfq.tables[2]["Notes"] == "rush"
