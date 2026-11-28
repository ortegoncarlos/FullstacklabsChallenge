import pytest

from ridgeline.matching import match_line
from ridgeline.schemas import Flag, MatchMethod

from .conftest import T, make_line


@pytest.mark.parametrize("desc, expected", [
    ("6204-2RS bearings", "RL171482"),
    ("6204-ZZ bearing", "RL177397"),
    ("5HP TEFC motor, 1800 rpm, 3 phase", "RL110322"),
    ("3 HP TEFC motor, 1800 rpm, 3 phase", "RL131571"),
    ('1" ball valve, 316 SS, full port', "RL185180"),
    ("Cut resistant glove A4, Large", "RL131850"),
])
def test_description_picks_the_right_spec(ref, desc, expected):
    r = match_line(make_line(desc, description=desc), ref, T)
    assert r.ridgeline_part_number == expected
    assert r.match_method == MatchMethod.DESCRIPTION
    assert r.confidence >= T, r


def test_unknown_competitor_part_falls_back_to_description(ref):
    line = make_line("APX-FL-HE10 Hyd. return element 10 micron cellulose", part="APX-FL-HE10",
                     description="Hyd. return element 10 micron cellulose")
    r = match_line(line, ref, T)
    assert r.ridgeline_part_number == "RL194646"
    assert r.match_method == MatchMethod.DESCRIPTION
    assert "APX-FL-HE10" in r.note


def test_no_match_is_unknown_part(ref):
    r = match_line(make_line("forklift tires 18x7-8 x4", description="forklift tires 18x7-8"), ref, T)
    assert r.ridgeline_part_number is None
    assert r.match_method is None
    assert r.confidence == 0.0
    assert Flag.UNKNOWN_PART in r.flags


def test_conflicting_spec_is_not_confident(ref):
    # There is no 6211 bearing: the 62xx-2RS bearings look close but the size conflicts.
    r = match_line(make_line("6211-2RS bearing", description="6211-2RS bearing"), ref, T)
    assert r.confidence < T
    assert r.ridgeline_part_number is None or Flag.LOW_CONFIDENCE in r.flags


def test_vague_description_has_multiple_candidates(ref):
    r = match_line(make_line("bearings", description="bearings"), ref, T)
    assert Flag.MULTIPLE_CANDIDATES in r.flags
    assert r.confidence < T


def test_unit_mismatch_is_flagged(ref):
    line = make_line('1/2-13 x 2" grade 8 hex bolts - 300', description='1/2-13 x 2" grade 8 hex bolts',
                     quantity=300, unit="ea")
    r = match_line(line, ref, T)
    assert r.ridgeline_part_number == "RL165435"
    assert "unit_mismatch" in r.flags
    assert "BX" in r.note


def test_unit_tie_break_does_not_inflate_confidence(ref):
    desc = '1/2-13 x 2" grade 8 hex bolts'
    with_unit = match_line(make_line(desc, description=desc, unit="boxes"), ref, T)
    without_unit = match_line(make_line(desc, description=desc, unit=None), ref, T)
    assert with_unit.ridgeline_part_number == without_unit.ridgeline_part_number == "RL165435"
    assert with_unit.confidence == without_unit.confidence


def test_matching_unit_is_not_flagged(ref):
    line = make_line('1/2-13 x 2" grade 8 hex bolts, 2 boxes', description='1/2-13 x 2" grade 8 hex bolts',
                     quantity=2, unit="boxes")
    r = match_line(line, ref, T)
    assert r.ridgeline_part_number == "RL165435"
    assert "unit_mismatch" not in r.flags
