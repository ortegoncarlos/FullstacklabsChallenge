"""Lookup cascade: Ridgeline part number -> cross-reference -> description -> LLM."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ridgeline.reference import ReferenceData
from ridgeline.reference.normalize import normalize_unit, ridgeline_key
from ridgeline.reference.replacements import Resolution
from ridgeline.schemas import ExtractedLine, Flag, MatchMethod

from .description import Candidate, rank

EXACT_CONFIDENCE = 1.0
XREF_CONFIDENCE = 0.95  # curated mapping, but someone else's catalog
# "pkg qty differs", "close sub", "check thickness": a human must look, so this
# sits below the default threshold (the cross_ref_note flag forces review anyway).
XREF_NOTE_CONFIDENCE = 0.7
REPLACED_PENALTY = 0.05  # a discontinued part was swapped for its replacement
DESCRIPTION_CAP = 0.95  # a fuzzy description match is never as sure as a part number
MIN_DESCRIPTION_SCORE = 0.6  # below this the best candidate is not a match at all
GAP_FOR_FULL = 0.1  # runner-up this far behind: no discount
CLOSE_GAP = 0.05  # runner-up closer than this: several candidates, pick none
UNIT_BONUS = 0.08  # tie-break for products sold in the unit the customer wrote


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


def description_confidence(best: float, runner_up: float) -> float:
    """Score of the best candidate, discounted when the runner-up is close.

    A gap of GAP_FOR_FULL or more keeps the full score; a gap of 0 halves it.
    Capped at DESCRIPTION_CAP: fuzzy text never counts as certain.
    """
    gap = max(0.0, best - runner_up)
    return min(DESCRIPTION_CAP, DESCRIPTION_CAP * min(1.0, best) * min(1.0, 0.5 + 0.5 * gap / GAP_FOR_FULL))


def _rank(line: ExtractedLine, ref: ReferenceData) -> list[Candidate]:
    query = line.description or line.as_written
    unit = normalize_unit(line.unit)
    ranked = rank(query, ref.products)
    if unit:  # the customer's unit breaks ties (boxes of gloves vs pairs of gloves)
        ranked = [Candidate(c.product, c.score + UNIT_BONUS) if c.product.unit == unit else c for c in ranked]
        ranked.sort(key=lambda c: c.score, reverse=True)
    return ranked


def _match_description(line: ExtractedLine, ref: ReferenceData) -> MatchResult | None:
    ranked = _rank(line, ref)
    if not ranked or ranked[0].score < MIN_DESCRIPTION_SCORE:
        return None
    best = ranked[0]
    runner_up = ranked[1].score if len(ranked) > 1 else 0.0
    close = [c for c in ranked if best.score - c.score < CLOSE_GAP]
    if len(close) > 1:
        # No basis to prefer one of several near-identical candidates: pick none.
        listed = ", ".join(c.product.part_number for c in close[:5]) + (", ..." if len(close) > 5 else "")
        return MatchResult(None, None, 0.0, (Flag.MULTIPLE_CANDIDATES,),
                           f"description matches {len(close)} parts equally well: {listed}")
    confidence = description_confidence(best.score, runner_up)
    note = None
    if len(ranked) > 1:
        note = f"closest alternative: {ranked[1].product.part_number} ({ranked[1].product.description})"
    return MatchResult(best.product.part_number, MatchMethod.DESCRIPTION, confidence, (), note)


def _unmatched_part_note(line: ExtractedLine) -> str | None:
    part = line.part_number_as_written
    return f"{part} not found in catalog or cross-reference" if part else None


def _check_unit(line: ExtractedLine, ref: ReferenceData, result: MatchResult) -> MatchResult:
    product = ref.get_product(result.ridgeline_part_number) if result.ridgeline_part_number else None
    if product is None or not line.unit or normalize_unit(line.unit) == product.unit:
        return result
    note = f"unit {line.unit!r} vs product unit {product.unit} ({product.description})"
    return _with(result, flags=("unit_mismatch",), note=note)


def _with(result: MatchResult, flags=(), note: str | None = None) -> MatchResult:
    notes = "; ".join(n for n in (result.note, note) if n) or None
    return MatchResult(result.ridgeline_part_number, result.match_method, result.confidence,
                       tuple(dict.fromkeys(result.flags + tuple(flags))), notes)


def _finalize(result: MatchResult, threshold: float) -> MatchResult:
    flags = []
    if result.ridgeline_part_number is None and not result.flags:
        flags.append(Flag.UNKNOWN_PART)
    elif result.ridgeline_part_number and result.confidence < threshold:
        flags.append(Flag.LOW_CONFIDENCE)
    result = _with(result, flags=flags)
    return MatchResult(result.ridgeline_part_number, result.match_method, round(result.confidence, 3),
                       result.flags, result.note)


def match_line(line: ExtractedLine, ref: ReferenceData, threshold: float, llm=None) -> MatchResult:
    result = _match_ridgeline(line, ref) or _match_cross_reference(line, ref)
    if result is None:
        result = _match_description(line, ref) or MatchResult(None, None, 0.0)
        result = _with(result, note=_unmatched_part_note(line))
    result = _check_unit(line, ref, result)
    return _finalize(result, threshold)
