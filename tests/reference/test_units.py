import pytest

from ridgeline.reference.normalize import CANONICAL_UNITS, normalize_unit


@pytest.mark.parametrize(
    "raw, expected",
    [
        # canonical units used in products.csv
        ("EA", "EA"), ("BX", "BX"), ("CS", "CS"), ("PK", "PK"),
        ("RL", "RL"), ("PR", "PR"), ("FT", "FT"),
        # variants seen in RFQs or common in purchasing
        ("ea", "EA"), ("each", "EA"), ("Ea.", "EA"), ("pc", "EA"),
        ("pcs", "EA"), ("piece", "EA"), ("pieces", "EA"),
        ("box", "BX"), ("boxes", "BX"), ("bxs", "BX"),
        ("case", "CS"), ("cases", "CS"), ("cs", "CS"),
        ("pk", "PK"), ("pack", "PK"), ("packs", "PK"), ("pkg", "PK"),
        ("ft", "FT"), ("feet", "FT"), ("foot", "FT"), ("ft.", "FT"),
        ("roll", "RL"), ("rolls", "RL"),
        ("pair", "PR"), ("pairs", "PR"), ("pr", "PR"),
        ("  Box ", "BX"),
    ],
)
def test_known_units_map_to_canonical(raw, expected):
    assert normalize_unit(raw) == expected


@pytest.mark.parametrize(
    "raw",
    # PAIL appears in rfq_03; the product is sold EA, but mapping a container
    # to a unit is a guess, so it must come back None and be flagged.
    ["PAIL", "drum", "dozen", "kit", "gal", "lot", "xyz", "", "   ", None],
)
def test_unknown_units_are_none(raw):
    assert normalize_unit(raw) is None


def test_canonical_units_match_products_csv():
    assert CANONICAL_UNITS == {"EA", "BX", "CS", "PK", "RL", "PR", "FT"}
