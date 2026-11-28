import pytest

from ridgeline.reference.normalize import normalize_part_number, ridgeline_key


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("RL159429", "RL159429"),
        ("rl159429", "RL159429"),
        ("  RL 159429 ", "RL159429"),
        ("RL-159429", "RL159429"),
        ("RL.159.429", "RL159429"),
        ("APX-BB-6206ZZ", "APXBB6206ZZ"),
        ("apx bb 6206zz", "APXBB6206ZZ"),
        ("APX-HF-JIC08-90", "APXHFJIC0890"),
        ("NF-220418", "NF220418"),
        ("NF 220418", "NF220418"),
        ("NF_220418", "NF220418"),
        ("MRD/984642", "MRD984642"),
        ("﻿NF-220418", "NF220418"),  # BOM from a CSV cell
        ("NF–220418", "NF220418"),  # en dash pasted from Word
        ("P/N: NF-220418", "NF220418"),
        ("PN# APX-VB-B55", "APXVBB55"),
        ("Part # RL159429", "RL159429"),
        ("Part No. RL159429", "RL159429"),
        ("Item #: NF-220418", "NF220418"),
        ("SKU RL159429", "RL159429"),
        ("#RL159429", "RL159429"),
    ],
)
def test_normalize_part_number(raw, expected):
    assert normalize_part_number(raw) == expected


def test_label_prefix_needs_a_separator():
    # "PN" glued to the number could be a real part prefix: keep it.
    assert normalize_part_number("PNX123") == "PNX123"


@pytest.mark.parametrize("raw", ["", "   ", None, "---", "P/N:"])
def test_empty_part_number_is_empty(raw):
    assert normalize_part_number(raw) == ""


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("RL159429", "RL159429"),
        ("rl-159429", "RL159429"),
        ("159429", "RL159429"),  # customer dropped the prefix
        ("RL0159429", "RL159429"),  # leading zero
        ("RL 015 9429", "RL159429"),
        ("NF-220418", None),
        ("APX-VB-B55", None),
        ("6204-2RS", None),
        ("", None),
    ],
)
def test_ridgeline_key(raw, expected):
    assert ridgeline_key(raw) == expected
