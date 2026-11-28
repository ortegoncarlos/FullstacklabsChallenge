from rfq_fixtures import rfq_01, rfq_02, rfq_03, rfq_05, rfq_06

from ridgeline.extraction import extract  # noqa: F401
from ridgeline.llm import FakeLLM
from ridgeline.schemas import EmailMessage, ExtractionResult, RFQInput


def run(rfq, ref, hint=None):
    fake = FakeLLM([ExtractionResult(customer_hint=hint, lines=[], non_item_rows=[])])
    return extract(rfq, fake, ref)


# --- cycle 5: customer resolution -----------------------------------------------

def test_customer_from_sender_domain(ref):
    assert run(rfq_06(), ref).customer_id == "C1008"  # dispatch@granitepeakmining
    assert run(rfq_05(), ref).customer_id == "C1009"  # lakeshorefoods


def test_customer_from_llm_name_hint_when_no_sender(ref):
    out = run(rfq_03(), ref, hint="Tri-County Water District")
    assert (out.customer_id, out.customer_name) == ("C1010", "Tri-County Water District")
    assert out.flags == []


def test_customer_from_email_in_document_text(ref):
    # rfq_02 is a PDF: no sender, but the buyer's email is in the footer
    assert run(rfq_02(), ref).customer_id == "C1007"


def test_unknown_customer_is_null_and_flagged(ref):
    rfq = RFQInput(rfq_id="x", uri="x.txt", content_markdown="- 2 ea widgets",
                   messages=[EmailMessage(sender="joe@nowhere.example", body="- 2 ea widgets")])
    out = run(rfq, ref, hint="Nowhere Widgets LLC")
    assert (out.customer_id, out.customer_name) == (None, None)
    assert out.flags == ["unknown_customer"]


def test_ridgeline_address_is_not_a_customer_hint(ref):
    # every email has To: quotes@ridgelinesupply.example; it must not match anyone
    out = run(rfq_01(), ref)
    assert out.customer_id == "C1003"


def test_without_llm_customer_name_in_the_text_is_used(ref):
    # rfq_03 has no email anywhere; its title row names the customer
    out = extract(rfq_03(), None, ref)
    assert (out.customer_id, out.flags) == ("C1010", [])
