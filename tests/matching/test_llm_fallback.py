from ridgeline.matching import match_line
from ridgeline.schemas import Flag, MatchMethod

from .conftest import T, make_line

GLOVES = make_line("nitrile gloves L", description="nitrile gloves L", unit=None)


class FakeLLM:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def __call__(self, line, candidates):
        self.calls.append([p.part_number for p in candidates])
        return self.answer


def test_without_llm_ambiguous_description_picks_nothing(ref):
    r = match_line(GLOVES, ref, T)
    assert r.ridgeline_part_number is None
    assert Flag.MULTIPLE_CANDIDATES in r.flags


def test_llm_chooses_among_top_candidates(ref):
    llm = FakeLLM("RL153354")
    r = match_line(GLOVES, ref, T, llm=llm)
    assert r.ridgeline_part_number == "RL153354"
    assert r.match_method == MatchMethod.LLM
    assert r.confidence < T
    assert Flag.LOW_CONFIDENCE in r.flags
    assert len(llm.calls) == 1
    assert {"RL153354", "RL131850"} <= set(llm.calls[0])
    assert len(llm.calls[0]) <= 5


def test_llm_answer_outside_candidates_is_ignored(ref):
    r = match_line(GLOVES, ref, T, llm=FakeLLM("RL999999"))
    assert r.ridgeline_part_number is None
    assert Flag.MULTIPLE_CANDIDATES in r.flags
    assert "RL999999" in r.note


def test_llm_not_called_for_confident_match(ref):
    llm = FakeLLM("RL177397")
    r = match_line(make_line("6204-2RS bearings", description="6204-2RS bearings"), ref, T, llm=llm)
    assert r.ridgeline_part_number == "RL171482"
    assert llm.calls == []


def test_unit_breaks_description_tie(ref):
    line = make_line("nitrile gloves L - a few boxes", description="nitrile gloves L", unit="boxes", quantity=None)
    r = match_line(line, ref, T)
    assert r.ridgeline_part_number == "RL153354"
    assert r.match_method == MatchMethod.DESCRIPTION
