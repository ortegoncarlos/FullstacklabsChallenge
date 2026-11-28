"""Customer resolution: by email domain first, then by name. Never by the LLM alone."""

import re

from ridgeline.reference import ReferenceData
from ridgeline.reference.models import Customer
from ridgeline.reference.normalize import normalize_customer_name
from ridgeline.schemas import RFQInput

UNKNOWN_CUSTOMER = "unknown_customer"
OWN_DOMAIN = "ridgelinesupply"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _emails(rfq: RFQInput) -> list[str]:
    found = [m.sender for m in rfq.messages if m.sender]
    found += [str(rfq.metadata[k]) for k in ("sender", "from") if rfq.metadata.get(k)]
    found += _EMAIL.findall(rfq.content_markdown or "")
    return [e for e in found if OWN_DOMAIN not in e.lower()]


def _unique(found) -> Customer | None:
    found = tuple(dict.fromkeys(found))
    return found[0] if len(found) == 1 else None


def find_customer(rfq: RFQInput, hint: str | None, ref: ReferenceData) -> Customer | None:
    """Exactly one candidate -> that customer; none or several -> None."""
    by_email = [c for email in _emails(rfq) for c in ref.find_customers(email=email)]
    if by_email:
        return _unique(by_email)
    if hint:
        return _unique(ref.find_customers(name=hint))
    # No email and no hint (rule-based path): a customer name written in the text.
    text = f" {normalize_customer_name(rfq.content_markdown)} "
    return _unique(c for c in ref.customers if f" {normalize_customer_name(c.name)} " in text)
