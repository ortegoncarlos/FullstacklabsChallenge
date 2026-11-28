"""Pipeline: RFQ files -> reviewable drafts in outputs/<rfq_id>.json.

load -> extract -> match each line -> RFQDraft. Drafts only: no prices, nothing
is sent anywhere, a quote specialist approves every quote.
"""

import logging
from dataclasses import dataclass
from pathlib import Path

from ridgeline.config import Settings
from ridgeline.extraction import extract
from ridgeline.llm import LLMClient
from ridgeline.loaders import load
from ridgeline.matching import match_line
from ridgeline.reference import ReferenceData
from ridgeline.reference.normalize import normalize_unit
from ridgeline.schemas import LineItem, RFQDraft, RFQInput

logger = logging.getLogger(__name__)

NO_LINES = "no line items extracted"
PIPELINE_FAILED = "pipeline_failed"
NO_LINE_ITEMS = "no_line_items"


@dataclass(frozen=True)
class Summary:
    rfq_id: str
    lines: int
    needs_review: int
    path: Path


def _flagged_draft(rfq_id: str, flag: str, note: str, rfq_flags=(),
                   customer_id=None, customer_name=None, non_item_rows=()) -> RFQDraft:
    """One flagged line for the reviewer (not a stub: rfq_01-03 may not be stubbed)."""
    line = LineItem.build(line=1, as_written=NO_LINES, flags=[flag, *rfq_flags], note=note)
    return RFQDraft(rfq_id=rfq_id, customer_id=customer_id, customer_name=customer_name,
                    lines=[line], non_item_rows=list(non_item_rows))


def draft_rfq(rfq: RFQInput, llm: LLMClient | None, ref: ReferenceData, threshold: float) -> RFQDraft:
    if rfq.metadata.get("needs_stub"):
        return RFQDraft.stub(rfq.rfq_id, str(rfq.metadata.get("stub_reason") or "could not read the RFQ"))
    ex = extract(rfq, llm, ref)
    rows = ex.result.non_item_rows
    if not ex.result.lines:
        return _flagged_draft(rfq.rfq_id, NO_LINE_ITEMS, "extraction found no line items; read the RFQ by hand",
                              ex.flags, ex.customer_id, ex.customer_name, rows)
    items = []
    for i, line in enumerate(ex.result.lines, 1):
        match = match_line(line, ref, threshold, llm=None)
        notes = "; ".join(n for n in (line.note, match.note) if n) or None
        unit = normalize_unit(line.unit) or line.unit
        items.append(LineItem.build(
            line=i, as_written=line.as_written, quantity=line.quantity, unit=unit,
            ridgeline_part_number=match.ridgeline_part_number, match_method=match.match_method,
            confidence=match.confidence, flags=[*line.flags, *match.flags, *ex.flags],
            note=notes, threshold=threshold))
    return RFQDraft(rfq_id=rfq.rfq_id, customer_id=ex.customer_id, customer_name=ex.customer_name,
                    lines=items, non_item_rows=list(rows))


def run(rfq_dir: str | Path, out_dir: str | Path, settings: Settings, llm: LLMClient | None,
        ref: ReferenceData | None = None, loader=load) -> list[Summary]:
    ref = ref if ref is not None else ReferenceData.load()
    summaries = []
    for path in sorted(p for p in Path(rfq_dir).iterdir() if p.is_file() and not p.name.startswith(".")):
        try:
            draft = draft_rfq(loader(path, settings=settings), llm, ref, settings.MATCH_THRESHOLD)
        except Exception as exc:  # one bad RFQ must not stop the others
            logger.warning("%s: pipeline failed (%s: %s)", path.name, type(exc).__name__, exc)
            draft = _flagged_draft(path.stem, PIPELINE_FAILED, f"pipeline error ({type(exc).__name__}); read the RFQ by hand")
        written = draft.write(out_dir)
        summaries.append(Summary(draft.rfq_id, len(draft.lines),
                                 sum(1 for item in draft.lines if item.needs_review), written))
    return summaries


def format_summary(summaries: list[Summary]) -> str:
    rows = [f"{'rfq':<26} {'lines':>5} {'needs_review':>12}"]
    rows += [f"{s.rfq_id:<26} {s.lines:>5} {s.needs_review:>12}" for s in summaries]
    return "\n".join(rows)
