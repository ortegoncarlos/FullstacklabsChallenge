"""Lookup cascade: Ridgeline part number -> cross-reference -> description -> LLM."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ridgeline.reference import ReferenceData
from ridgeline.reference.normalize import ridgeline_key
from ridgeline.reference.replacements import Resolution
from ridgeline.schemas import ExtractedLine, Flag, MatchMethod

EXACT_CONFIDENCE = 1.0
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


def match_line(line: ExtractedLine, ref: ReferenceData, threshold: float, llm=None) -> MatchResult:
    return _match_ridgeline(line, ref) or MatchResult(None, None, 0.0)
