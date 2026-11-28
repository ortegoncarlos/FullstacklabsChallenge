"""extract(): LLM-first extraction with deterministic guardrails."""

from dataclasses import dataclass, field

from ridgeline.llm import LLMClient
from ridgeline.reference import ReferenceData
from ridgeline.schemas import ExtractionResult, RFQInput

from .prompt import SYSTEM_PROMPT, user_prompt


@dataclass
class Extraction:
    result: ExtractionResult
    customer_id: str | None
    customer_name: str | None
    flags: list[str] = field(default_factory=list)  # RFQ-level flags (e.g. unknown_customer)


def extract(rfq: RFQInput, llm: LLMClient | None, ref: ReferenceData) -> Extraction:
    markdown = rfq.content_markdown or ""
    raw = llm.complete_json(SYSTEM_PROMPT, user_prompt(markdown), ExtractionResult)
    result = ExtractionResult.model_validate_json(raw)
    customer = _find_customer(rfq, result.customer_hint, ref)
    return Extraction(result, customer.customer_id, customer.name)


def _find_customer(rfq, hint, ref):
    for message in rfq.messages:
        found = ref.find_customers(email=message.sender)
        if len(found) == 1:
            return found[0]
    return None
