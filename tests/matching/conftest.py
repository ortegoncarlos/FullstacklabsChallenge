from pathlib import Path

import pytest

from ridgeline.reference import ReferenceData
from ridgeline.schemas import ExtractedLine

REPO = Path(__file__).resolve().parents[2]
T = 0.8


@pytest.fixture(scope="session")
def ref():
    return ReferenceData.load(REPO)


def make_line(as_written, part=None, description=None, quantity=1, unit="EA"):
    return ExtractedLine(
        as_written=as_written, quantity=quantity, unit=unit,
        part_number_as_written=part, description=description, flags=[], note=None,
    )
