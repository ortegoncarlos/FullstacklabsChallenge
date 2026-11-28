import pytest

from ridgeline.reference.normalize import description_tokens, normalize_description


@pytest.mark.parametrize(
    "raw, expected",
    [
        # inch marks and fractions -> decimal + "in"
        ('1/2"', "0.5 in"),
        ("1/2 in", "0.5 in"),
        ("0.5 in", "0.5 in"),
        ("1/2 inch", "0.5 in"),
        ('1-1/2"', "1.5 in"),
        ("1 1/2 in", "1.5 in"),
        ("21/32 in top width", "0.6562 in top width"),
        ("1/16 thk", "0.0625 thick"),
        # thread specs keep their pitch
        ("1/2-13 x 2 in", "0.5 13 x 2 in"),
        ('1/2-13 x 2"', "0.5 13 x 2 in"),
        ("5/16-18 x 1-1/2 in", "0.3125 18 x 1.5 in"),
        # non-fraction slashes are not converted
        ("208-230/460V", "208 230 460 v"),
        ("56/145T/184T frame", "56 145t 184t frame"),
        # feet
        ("10 ft box", "10 ft box"),
        ("50'", "50 ft"),
        ("100 feet", "100 ft"),
        # pound marks: "150#" is a pressure class, "#40" a chain size
        ("2\" flange gaskets 150#", "2 in flange gasket 150 lb"),
        ("ANSI #40 roller chain", "ansi 40 roller chain"),
        ("NLGI #2", "nlgi 2"),
        # abbreviations
        ("316 SS", "316 stainless steel"),
        ("316 S/S", "316 stainless steel"),
        ("valve w/ handle", "valve with handle"),
        ("valve w/o handle", "valve without handle"),
        ("Hyd. return element", "hydraulic return element"),
        ("AW46 hyd oil 5 gal", "aw46 hydraulic oil 5 gal"),
        ("5 gallon pail", "5 gal pail"),
        ("3/4 brass ball valve FP", "0.75 brass ball valve full port"),
        ("bolts 3/8 x 1 1/2 gr5", "bolt 0.375 x 1.5 grade 5"),
        ("gr 8 hex bolts", "grade 8 hex bolt"),
        ("cs of 12", "case of 12"),
        ("90 deg elbow", "90 deg elbow"),
        ("90° elbow", "90 deg elbow"),
        # units glued to numbers
        ("5HP", "5 hp"),
        ("3 HP TEFC motor, 1800 rpm", "3 hp tefc motor 1800 rpm"),
        ("10 micron", "10 micron"),
        ("12mm", "12 mm"),
        ("5 mil", "5 mil"),
        ("3 phase", "3 phase"),
        ("3-phase", "3 phase"),
        ("3ph", "3 phase"),
        # dimensions
        ("20x20x2 pleated filter", "20 x 20 x 2 pleated filter"),
        ("12x24x2 in", "12 x 24 x 2 in"),
        # bearing designations survive
        ("6204-2RS bearings", "6204 2rs bearing"),
        ("Ball bearing 6206 ZZ shielded", "ball bearing 6206 zz shielded"),
        # glove sizes
        ("Cut resistant glove A4, Large", "cut resistant glove a4 l"),
        ("nitrile gloves L", "nitrile glove l"),
        # punctuation, unicode quotes, spacing
        ("  Ball valve 1”,  316 SS ", "ball valve 1 in 316 stainless steel"),
        ("lead-free brass, full port (NPT)", "lead free brass full port npt"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize_description(raw, expected):
    assert normalize_description(raw) == expected


def test_rfq_and_product_descriptions_converge():
    rfq = normalize_description('1" ball valve, 316 SS, full port')
    product = normalize_description("Ball valve 1 in, 316 stainless steel, full port, NPT, 1000 WOG")
    assert set(description_tokens(rfq)) <= set(description_tokens(product))


def test_description_tokens():
    assert description_tokens('1/2" SS ball valve') == ["0.5", "in", "stainless", "steel", "ball", "valve"]
    assert description_tokens("") == []


@pytest.mark.parametrize(
    "word, expected",
    [
        ("glasses", "glass"), ("boxes", "box"), ("brass", "brass"),
        ("bearings", "bearing"), ("pieces", "piece"), ("lbs", "lb"),
        ("plus", "plus"), ("supplies", "supply"),
    ],
)
def test_plurals_are_singularized(word, expected):
    assert normalize_description(word) == expected


def test_normalization_is_idempotent_on_all_products():
    import csv
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "products.csv"
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            once = normalize_description(row["description"])
            assert normalize_description(once) == once, row["part_number"]
