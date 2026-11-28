from ridgeline.matching import match_line
from ridgeline.schemas import Flag, MatchMethod

from .conftest import T, make_line


def test_exact_ridgeline_part_number(ref):
    r = match_line(make_line("RL159429 x 3", part="RL159429", unit=None), ref, T)
    assert r.ridgeline_part_number == "RL159429"
    assert r.match_method == MatchMethod.RIDGELINE_PART_NUMBER
    assert r.confidence == 1.0
    assert r.flags == ()


def test_ridgeline_number_found_in_as_written(ref):
    r = match_line(make_line("rl159429 x 3", unit=None), ref, T)
    assert r.ridgeline_part_number == "RL159429"
    assert r.match_method == MatchMethod.RIDGELINE_PART_NUMBER


def test_discontinued_ridgeline_part_follows_replacement(ref):
    r = match_line(make_line("RL150432 - 5", part="RL150432"), ref, T)
    assert r.ridgeline_part_number == "RL120374"
    assert r.match_method == MatchMethod.RIDGELINE_PART_NUMBER
    assert Flag.DISCONTINUED_REPLACED in r.flags
    assert 0.8 <= r.confidence < 1.0
    assert "RL150432" in r.note
