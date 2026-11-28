import pytest
from pydantic import ValidationError

from ridgeline.schemas import Flag, LineItem, MatchMethod, parse_quantity


def matched(**overrides):
    data = dict(
        line=1,
        as_written="20 ea 6204-2RS bearings",
        quantity=20,
        unit="EA",
        ridgeline_part_number="RL100001",
        match_method="cross_reference",
        confidence=0.95,
        flags=[],
    )
    data.update(overrides)
    return LineItem(**data)


# --- valid lines ---------------------------------------------------------

def test_clean_match_does_not_need_review():
    item = matched()
    assert item.needs_review is False
    assert item.match_method is MatchMethod.CROSS_REFERENCE


def test_output_dict_has_exactly_checker_keys():
    out = matched().to_output_dict()
    assert set(out) == {
        "line", "as_written", "quantity", "unit", "ridgeline_part_number",
        "match_method", "confidence", "needs_review", "flags",
    }
    assert out["match_method"] == "cross_reference"
    assert "note" not in out


def test_note_is_kept_when_present():
    assert matched(note="pkg qty differs", flags=[Flag.CROSS_REF_NOTE]).to_output_dict()["note"] == "pkg qty differs"


def test_no_price_fields():
    assert not any("price" in name for name in LineItem.model_fields)


# --- invalid lines -------------------------------------------------------

@pytest.mark.parametrize("field,value", [
    ("price", 1.0),
    ("unit_price", 3.2),
    ("expected_part_number", "RL1"),
])
def test_extra_fields_rejected(field, value):
    with pytest.raises(ValidationError):
        matched(**{field: value})


@pytest.mark.parametrize("overrides", [
    {"line": 0},
    {"line": True},
    {"line": "1"},
    {"as_written": ""},
    {"as_written": "   "},
    {"quantity": "20"},
    {"quantity": True},
    {"quantity": float("nan")},
    {"quantity": float("inf")},
    {"confidence": 1.2},
    {"confidence": -0.1},
    {"match_method": "fuzzy"},
    {"flags": [""]},
])
def test_invalid_values_rejected(overrides):
    with pytest.raises(ValidationError):
        matched(**overrides)


def test_match_method_requires_part_number():
    with pytest.raises(ValidationError):
        matched(ridgeline_part_number=None, needs_review=True)


def test_part_number_requires_match_method():
    with pytest.raises(ValidationError):
        matched(match_method=None)


# --- needs_review invariant ------------------------------------------------

@pytest.mark.parametrize("overrides", [
    {"flags": ["missing_unit"]},
    {"confidence": 0.5},
    {"confidence": None},
    {"ridgeline_part_number": None, "match_method": None},
])
def test_needs_review_false_rejected_when_review_required(overrides):
    with pytest.raises(ValidationError, match="needs_review"):
        matched(needs_review=False, **overrides)


@pytest.mark.parametrize("overrides", [
    {"flags": ["missing_unit"]},
    {"confidence": 0.5},
    {"ridgeline_part_number": None, "match_method": None, "confidence": 0.0},
])
def test_needs_review_computed_when_omitted(overrides):
    assert matched(**overrides).needs_review is True


def test_explicit_review_on_clean_line_is_allowed():
    assert matched(needs_review=True).needs_review is True


def test_flags_deduplicated_in_order():
    assert matched(flags=["b", "a", "b"]).flags == ["b", "a"]


# --- flagged, not guessed ----------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    (20, 20), (2.5, 2.5), (20.0, 20), ("20", 20), (" 1,000 ", 1000), ("2.5", 2.5),
])
def test_parse_quantity_accepts_plain_numbers(raw, expected):
    assert parse_quantity(raw) == (expected, [])


@pytest.mark.parametrize("raw", ["2 boxes", "a few", "20-30", "-5", 0, -1, True, float("nan"), [3]])
def test_parse_quantity_flags_unparseable(raw):
    assert parse_quantity(raw) == (None, [Flag.UNPARSEABLE_QUANTITY])


@pytest.mark.parametrize("raw", [None, "", "  "])
def test_parse_quantity_flags_missing(raw):
    assert parse_quantity(raw) == (None, [Flag.MISSING_QUANTITY])


def test_build_flags_bad_quantity_instead_of_guessing():
    item = LineItem.build(
        line=4, as_written='1/2-13 x 2" grade 8 hex bolts, 2 boxes', quantity="2 boxes",
        unit="BX", ridgeline_part_number="RL100002", match_method="description", confidence=0.9,
    )
    assert item.quantity is None
    assert Flag.UNPARSEABLE_QUANTITY in item.flags
    assert item.needs_review is True


def test_build_flags_missing_unit():
    item = LineItem.build(line=1, as_written="10 A42 v-belts", quantity=10, unit=" ",
                          ridgeline_part_number="RL100003", match_method="description", confidence=0.9)
    assert item.unit is None
    assert item.flags == [Flag.MISSING_UNIT]
    assert item.needs_review is True


def test_build_unmatched_line():
    item = LineItem.build(line=1, as_written="Same grease as last order", quantity=2, unit="CS",
                          match_method="llm", confidence=0.7)
    assert item.ridgeline_part_number is None
    assert item.match_method is None
    assert item.confidence == 0.0
    assert item.flags == [Flag.UNKNOWN_PART]
    assert item.needs_review is True


def test_build_low_confidence_match():
    item = LineItem.build(line=1, as_written="6204 bearing", quantity=1, unit="EA",
                          ridgeline_part_number="RL100004", match_method="description", confidence=0.6)
    assert item.flags == [Flag.LOW_CONFIDENCE]
    assert item.needs_review is True


def test_build_clean_line_has_no_flags():
    item = LineItem.build(line=1, as_written="RL159429 x 3", quantity="3", unit="EA",
                          ridgeline_part_number="RL159429", match_method="ridgeline_part_number",
                          confidence=1.0)
    assert item.flags == []
    assert item.needs_review is False
    assert item.quantity == 3
