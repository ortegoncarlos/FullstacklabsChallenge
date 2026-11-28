"""Optional live test against Azure OpenAI. Runs only with RIDGELINE_LIVE_LLM=1."""

import os
from pathlib import Path

import pytest
from rfq_fixtures import rfq_05

from ridgeline.config import load_settings
from ridgeline.extraction import extract
from ridgeline.llm import llm_from_settings

ENV_FILE = Path("/workspaces/FullstacklabsChallenge/.env")

pytestmark = pytest.mark.skipif(os.environ.get("RIDGELINE_LIVE_LLM") != "1", reason="set RIDGELINE_LIVE_LLM=1")


def test_live_rfq_05_applies_amendments(ref):
    llm = llm_from_settings(load_settings(ENV_FILE, environ={**os.environ, "ENABLE_LLM": "true"}))
    assert llm is not None, "AZ_LLM_* settings missing"

    out = extract(rfq_05(), llm, ref)

    assert out.flags == []
    lines = out.result.lines
    motor = next(ln for ln in lines if "motor" in ln.as_written.lower())
    gaskets = next(ln for ln in lines if "gasket" in ln.as_written.lower())
    assert "amended" in motor.flags and "5" in f"{motor.description} {motor.note}"
    assert gaskets.quantity == 40 and "amended" in gaskets.flags
    assert all("ungrounded" not in ln.flags for ln in lines)
    assert out.customer_id == "C1009"
