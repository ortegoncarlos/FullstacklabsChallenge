"""Matching: assign a Ridgeline part number + confidence to an extracted line."""

from .matcher import CandidateChooser, MatchResult, match_line

__all__ = ["CandidateChooser", "MatchResult", "match_line"]
