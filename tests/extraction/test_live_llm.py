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
    def find(word):
        return next(ln for ln in lines if word in f"{ln.as_written} {ln.description}".lower())

    motor, gaskets = find("motor"), find("gasket")
    assert "amended" in motor.flags and "5" in f"{motor.description} {motor.note}"
    assert gaskets.quantity == 40 and "amended" in gaskets.flags
    # the routed model varies; a bad as_written must at least be flagged, never silently accepted
    for ln in lines:
        assert ln.as_written.lower() in rfq_05().content_markdown.lower() or "ungrounded" in ln.flags
    assert out.customer_id == "C1009"
