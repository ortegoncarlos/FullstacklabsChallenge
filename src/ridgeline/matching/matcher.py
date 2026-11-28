"""Lookup cascade: Ridgeline part number -> cross-reference -> description -> LLM."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ridgeline.reference import ReferenceData
from ridgeline.reference.normalize import ridgeline_key
from ridgeline.reference.replacements import Resolution
from ridgeline.schemas import ExtractedLine, Flag, MatchMethod

EXACT_CONFIDENCE = 1.0
XREF_CONFIDENCE = 0.95  # curated mapping, but someone else's catalog
# "pkg qty differs", "close sub", "check thickness": a human must look, so this
# sits below the default threshold (the cross_ref_note flag forces review anyway).
XREF_NOTE_CONFIDENCE = 0.7
REPLACED_PENALTY = 0.05  # a discontinued part was swapped for its replacement


@dataclass(frozen=True)
class MatchResult:
    ridgeline_part_number: str | None
    match_method: MatchMethod | None
    confidence: float
    flags: tuple[str, ...] = ()
    note: str | None = None


def _candidate_tokens(line: ExtractedLine) -> list[str]:
    """part_number_as_written first, then every token of as_written."""
    tokens = [line.part_number_as_written] if line.part_number_as_written else []
    tokens += [t for t in re.split(r"[\s,;()]+", line.as_written) if t]
    return list(dict.fromkeys(tokens))


def _from_resolution(res: Resolution, method: MatchMethod, confidence: float) -> MatchResult:
    if res.replaced:
        note = f"{res.chain[0]} is discontinued, replaced by {res.product.part_number}"
        return MatchResult(res.product.part_number, method, confidence - REPLACED_PENALTY,
                           (Flag.DISCONTINUED_REPLACED,), note)
    return MatchResult(res.product.part_number, method, confidence)


def _match_ridgeline(line: ExtractedLine, ref: ReferenceData) -> MatchResult | None:
    for token in _candidate_tokens(line):
        if ridgeline_key(token) and ref.find_products(token):
            res = ref.resolve(token)
            if res.ok:
                return _from_resolution(res, MatchMethod.RIDGELINE_PART_NUMBER, EXACT_CONFIDENCE)
    return None


def _match_cross_reference(line: ExtractedLine, ref: ReferenceData) -> MatchResult | None:
    for token in _candidate_tokens(line):
        hits = ref.lookup_competitor(token)
        if not hits:
            continue
        targets = {h.row.ridgeline_part_number for h in hits}
        if len(targets) > 1:
            # Conflicting cross-reference rows: no basis to prefer one, so pick none.
            listed = "; ".join(
                h.row.ridgeline_part_number + (f" ({h.row.notes})" if h.row.notes else "") for h in hits
            )
            note = f"{hits[0].row.competitor_part_number} cross-references several parts: {listed}"
            return MatchResult(None, None, 0.0, (Flag.MULTIPLE_CANDIDATES,), note)
        hit = hits[0]
        if not hit.resolution.ok:
            continue
        result = _from_resolution(hit.resolution, MatchMethod.CROSS_REFERENCE, XREF_CONFIDENCE)
        if hit.row.notes:
            note = "; ".join(n for n in (f"cross-reference note: {hit.row.notes}", result.note) if n)
            result = MatchResult(result.ridgeline_part_number, result.match_method,
                                 min(result.confidence, XREF_NOTE_CONFIDENCE),
                                 result.flags + (Flag.CROSS_REF_NOTE,), note)
        return result
    return None


def _finalize(result: MatchResult, threshold: float) -> MatchResult:
    flags = list(result.flags)
    if result.ridgeline_part_number and result.confidence < threshold:
        flags.append(Flag.LOW_CONFIDENCE)
    return MatchResult(result.ridgeline_part_number, result.match_method, round(result.confidence, 3),
                       tuple(dict.fromkeys(flags)), result.note)


def match_line(line: ExtractedLine, ref: ReferenceData, threshold: float, llm=None) -> MatchResult:
    result = (
        _match_ridgeline(line, ref)
        or _match_cross_reference(line, ref)
        or MatchResult(None, None, 0.0)
    )
    return _finalize(result, threshold)
