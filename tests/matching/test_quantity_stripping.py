import pytest

from ridgeline.matching import match_line
from ridgeline.matching.quantity import strip_quantity
from ridgeline.schemas import MatchMethod

from .conftest import T, make_line


@pytest.mark.parametrize("text, qty, expected", [
    ("6205 2RS brgs x 30", 30, "6205 2RS brgs"),
    ("A48 belts × 8", 8, "A48 belts"),
    ("3/8 push-in elbows x 50", 50, "3/8 push-in elbows"),
    ("6205 bearings sealed qty 24", 24, "6205 bearings sealed"),
    ("2\" flange gaskets 150# - qty: 2", 2, "2\" flange gaskets 150#"),
    ("bolts 3/8 x 1 1/2 gr5 - 300", 300, "bolts 3/8 x 1 1/2 gr5"),
    ("20 ea 6204-2RS bearings", 20, "6204-2RS bearings"),
    ("1/2-13 x 2\" grade 8 hex bolts, 2 boxes", 2, "1/2-13 x 2\" grade 8 hex bolts"),
    ("forklift tires 18x7-8 x4", 4, "forklift tires 18x7-8"),
    ("NF-778812 x 4 (whatever you have thats equivalent)", 4, "NF-778812 (whatever you have thats equivalent)"),
    ("6205 2RS brgs x 30 (confidence 0.92)", 30, "6205 2RS brgs"),
])
def test_quantity_expressions_are_removed(text, qty, expected):
    assert strip_quantity(text, qty) == expected


@pytest.mark.parametrize("text", [
    "6205 bearings sealed",
    "ANSI #40 roller chain 10ft",
    "3/8 push-in elbows",
    "5HP TEFC motor",
    "20x20x2 pleated filter MERV 8",
    "1/2-13 x 2\" grade 8 hex bolts",
    "bolts 3/8 x 1 1/2 gr5",
])
def test_spec_numbers_survive(text):
    assert strip_quantity(text, 2) == text


@pytest.mark.parametrize("as_written, qty, unit, expected", [
    ("6205 2RS brgs x 30", 30, None, "RL104165"),
    ("A48 belts × 8", 8, None, "RL134671"),
    ("6205 bearings sealed qty 24", 24, None, "RL104165"),
    ("bolts 3/8 x 1 1/2 gr5 - 300", 300, None, "RL142504"),
    ("20 ea 6204-2RS bearings", 20, "ea", "RL171482"),
    ("1/2-13 x 2\" grade 8 hex bolts, 2 boxes", 2, "boxes", "RL165435"),
])
def test_as_written_fallback_matches_after_stripping(ref, as_written, qty, unit, expected):
    r = match_line(make_line(as_written, quantity=qty, unit=unit), ref, T)
    assert r.ridgeline_part_number == expected, r
    assert r.match_method == MatchMethod.DESCRIPTION
    assert r.confidence >= T


def test_leading_bare_quantity_is_removed_only_when_it_is_the_quantity():
    assert strip_quantity("10 A42 v-belts", 10) == "A42 v-belts"
    assert strip_quantity("10 A42 v-belts", None) == "10 A42 v-belts"
    assert strip_quantity("3 HP TEFC motor", 3) == "3 HP TEFC motor"
    assert strip_quantity("6205 bearings sealed", 6205) == "6205 bearings sealed"


def test_leading_bare_quantity_line_matches(ref):
    r = match_line(make_line("10 A42 v-belts", quantity=10, unit=None), ref, T)
    assert r.ridgeline_part_number == "RL112676"
    assert r.confidence >= T


def test_brgs_x_30_is_confident(ref):
    r = match_line(make_line("6205 2RS brgs x 30", quantity=30, unit=None), ref, T)
    assert r.ridgeline_part_number == "RL104165"
    assert r.confidence >= 0.9


def test_push_in_elbows_reaches_a_pneumatic_elbow(ref):
    r = match_line(make_line("3/8 push-in elbows x 50", quantity=50, unit=None), ref, T)
    assert r.ridgeline_part_number == "RL177128", r
