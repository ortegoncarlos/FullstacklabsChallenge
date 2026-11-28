from pathlib import Path

import pytest

RFQS = Path(__file__).resolve().parents[2] / "rfqs"


@pytest.fixture
def rfqs() -> Path:
    return RFQS
