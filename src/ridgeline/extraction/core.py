"""extract(): LLM-first extraction with deterministic guardrails."""

import logging
from dataclasses import dataclass, field

from pydantic import ValidationError

from ridgeline.llm import LLMClient
from ridgeline.reference import ReferenceData
from ridgeline.schemas import ExtractedLine, ExtractionResult, RFQInput

from .customer import UNKNOWN_CUSTOMER, find_customer
from .fallback import rule_based_extract, strip_ocr_confidence
from .grounding import check_grounding
from .prompt import RETRY_TEMPLATE, SYSTEM_PROMPT, user_prompt

logger = logging.getLogger(__name__)

LLM_EXTRACTION_FAILED = "llm_extraction_failed"
_EMPTY = ExtractionResult(customer_hint=None, lines=[], non_item_rows=[])


@dataclass
class Extraction:
    result: ExtractionResult
    customer_id: str | None
    customer_name: str | None
    flags: list[str] = field(default_factory=list)  # RFQ-level flags (e.g. unknown_customer)


def extract(rfq: RFQInput, llm: LLMClient | None, ref: ReferenceData) -> Extraction:
    markdown = rfq.content_markdown or ""
    flags: list[str] = []
    if llm is None:
        result = rule_based_extract(markdown, chain=len(rfq.messages) > 1)
    else:
        result = _ask_llm(llm, markdown, rfq.rfq_id)
    if result is None:
        result = _EMPTY.model_copy(deep=True)
        flags.append(LLM_EXTRACTION_FAILED)
    lines = [_clean(line) for line in result.lines]
    result = result.model_copy(update={"lines": check_grounding(lines, markdown)})
    customer = find_customer(rfq, result.customer_hint, ref)
    if customer is None:
        return Extraction(result, None, None, [*flags, UNKNOWN_CUSTOMER])
    return Extraction(result, customer.customer_id, customer.name, flags)


def _clean(line: ExtractedLine) -> ExtractedLine:
    """Remove OCR confidence annotations the model may have copied."""
    as_written = strip_ocr_confidence(line.as_written) or line.as_written
    description = strip_ocr_confidence(line.description)
    if (as_written, description) == (line.as_written, line.description):
        return line
    return line.model_copy(update={"as_written": as_written, "description": description})


def _ask_llm(llm: LLMClient, markdown: str, rfq_id: str) -> ExtractionResult | None:
    """Validated result, or None after two failed attempts (one retry with the error)."""
    prompt = user_prompt(markdown)
    for attempt in (1, 2):
        try:
            raw = llm.complete_json(SYSTEM_PROMPT, prompt, ExtractionResult)
            return ExtractionResult.model_validate_json(raw)
        except ValidationError as exc:
            logger.warning("%s: LLM answer failed validation (attempt %d)", rfq_id, attempt)
            prompt = RETRY_TEMPLATE.format(error=exc, rfq=markdown)
        except Exception as exc:  # network, auth, content filter...: never crash the pipeline
            logger.warning("%s: LLM call failed (attempt %d): %s", rfq_id, attempt, type(exc).__name__)
    return None

