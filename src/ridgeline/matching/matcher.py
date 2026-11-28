"""Lookup cascade: Ridgeline part number -> cross-reference -> description -> LLM."""

from __future__ import annotations

from dataclasses import dataclass

from ridgeline.reference import ReferenceData
from ridgeline.schemas import ExtractedLine, MatchMethod


@dataclass(frozen=True)
class MatchResult:
    ridgeline_part_number: str | None
    match_method: MatchMethod | None
    confidence: float
    flags: tuple[str, ...] = ()
    note: str | None = None


def match_line(line: ExtractedLine, ref: ReferenceData, threshold: float, llm=None) -> MatchResult:
    return MatchResult(None, None, 0.0)
