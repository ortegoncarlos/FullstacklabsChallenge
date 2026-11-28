import pytest

from ridgeline.reference import ReferenceData


@pytest.fixture(scope="session")
def ref():
    return ReferenceData.load()
