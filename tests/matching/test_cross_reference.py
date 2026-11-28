from ridgeline.matching import match_line
from ridgeline.schemas import Flag, MatchMethod

from .conftest import T, make_line


def test_clean_cross_reference(ref):
    r = match_line(make_line("APX-BB-6206ZZ Ball bearing 6206 ZZ shielded", part="APX-BB-6206ZZ"), ref, T)
    assert r.ridgeline_part_number == "RL178907"
    assert r.match_method == MatchMethod.CROSS_REFERENCE
    assert r.confidence >= T
    assert r.flags == ()


def test_competitor_part_found_in_as_written_tokens(ref):
    r = match_line(make_line("need 4 of apx-vb-b55 please"), ref, T)
    assert r.ridgeline_part_number == "RL125203"
    assert r.match_method == MatchMethod.CROSS_REFERENCE


def test_cross_reference_to_discontinued_part_follows_replacement(ref):
    r = match_line(make_line("APX-HF-JIC08-90 JIC -08 x 1/2 NPT 90 elbow", part="APX-HF-JIC08-90"), ref, T)
    assert r.ridgeline_part_number == "RL120374"
    assert r.match_method == MatchMethod.CROSS_REFERENCE
    assert Flag.DISCONTINUED_REPLACED in r.flags
    assert "RL150432" in r.note


def test_cross_reference_note_lowers_confidence_below_threshold(ref):
    r = match_line(make_line('NF-118204 3" flange gasket 150#', part="NF-118204"), ref, T)
    assert r.ridgeline_part_number == "RL124050"
    assert r.match_method == MatchMethod.CROSS_REFERENCE
    assert Flag.CROSS_REF_NOTE in r.flags
    assert Flag.LOW_CONFIDENCE in r.flags
    assert "check thickness" in r.note
    assert r.confidence < T


def test_ambiguous_cross_reference_picks_nothing(ref):
    r = match_line(make_line("NF-610338 x 10", part="NF-610338"), ref, T)
    assert r.ridgeline_part_number is None
    assert r.match_method is None
    assert r.confidence == 0.0
    assert Flag.MULTIPLE_CANDIDATES in r.flags
    assert "RL177128" in r.note and "RL107716" in r.note
    assert "dup? Maria to confirm" in r.note


def test_ridgeline_number_wins_over_cross_reference(ref):
    r = match_line(make_line("RL159429 (was APX-VB-B55)", part="RL159429"), ref, T)
    assert r.match_method == MatchMethod.RIDGELINE_PART_NUMBER
