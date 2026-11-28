import pytest

from ridgeline.reference.normalize import (
    email_domain,
    email_domain_hint,
    name_matches_domain_hint,
    normalize_customer_name,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Clearwater Bottling Co.", "clearwater bottling"),
        ("clearwater bottling company", "clearwater bottling"),
        ("Tri-County Water District", "tri county water district"),
        ("Kowalski Machine Works, Inc.", "kowalski machine works"),
        ("Acme & Sons LLC", "acme and sons"),
        ("  MESA   Fabrication ", "mesa fabrication"),
        ("Bayou Marine Services Corp", "bayou marine services"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize_customer_name(raw, expected):
    assert normalize_customer_name(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("lortega@mesafab.example", "mesafab.example"),
        ("Luis Ortega <LOrtega@MesaFab.example>", "mesafab.example"),
        ("From: dispatch@granitepeakmining.example", "granitepeakmining.example"),
        ("kellis@clearwaterbottling.example", "clearwaterbottling.example"),
        ("no email here", None),
        (None, None),
    ],
)
def test_email_domain(raw, expected):
    assert email_domain(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("lortega@mesafab.example", "mesafab"),
        ("npatel@mail.lakeshorefoods.com", "lakeshorefoods"),
        ("a@tri-county.org", "tricounty"),
        ("a@foo.co.uk", "foo"),
        ("nothing", None),
    ],
)
def test_email_domain_hint(raw, expected):
    assert email_domain_hint(raw) == expected


@pytest.mark.parametrize(
    "name, hint, expected",
    [
        ("Mesa Fabrication", "mesafab", True),  # prefix of compact name
        ("Lakeshore Foods", "lakeshorefoods", True),
        ("Clearwater Bottling Co.", "clearwaterbottling", True),
        ("Granite Peak Mining", "granitepeakmining", True),
        ("Tri-County Water District", "tcwd", True),  # acronym
        ("Mesa Fabrication", "mesa", False),  # too short to be trusted
        ("Desert Sun Plastics", "mesafab", False),
        ("Mesa Fabrication", None, False),
    ],
)
def test_name_matches_domain_hint(name, hint, expected):
    assert name_matches_domain_hint(name, hint) is expected
