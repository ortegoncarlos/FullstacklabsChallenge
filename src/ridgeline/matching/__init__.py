"""Matching: assign a Ridgeline part number + confidence to an extracted line."""

from .matcher import MatchResult, match_line

__all__ = ["MatchResult", "match_line"]
