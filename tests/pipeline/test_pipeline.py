import importlib.util
import json
from pathlib import Path

import pytest

from ridgeline.__main__ import main
from ridgeline.config import Settings
from ridgeline.llm import FakeLLM
from ridgeline.pipeline import NO_LINES, draft_rfq, run
from ridgeline.reference import ReferenceData
from ridgeline.schemas import ExtractedLine, ExtractionResult, RFQInput

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = ["rfq_01_email", "rfq_02_clearwater", "rfq_03_tricounty",
            "rfq_04_handwritten", "rfq_05_forwarded_chain", "rfq_06_messy"]


def _checker():
    spec = importlib.util.spec_from_file_location("check_submission", ROOT / "check_submission.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def ref():
    return ReferenceData.load()


def _rfq(rfq_id="rfq_01_email", text="Hello", **kw):
    return RFQInput(rfq_id=rfq_id, uri=f"{rfq_id}.txt", content_markdown=text, **kw)


def test_stub_when_loader_says_so(ref):
    rfq = RFQInput(rfq_id="rfq_04_handwritten", uri="x.png",
                   metadata={"needs_stub": True, "stub_reason": "OCR not configured"})
    draft = draft_rfq(rfq, None, ref, 0.8)
    assert draft.lines[0].flags == ["stub"] and draft.lines[0].note == "OCR not configured"


def test_zero_lines_gives_one_flagged_line_not_a_stub(ref):
    empty = ExtractionResult(customer_hint=None, lines=[], non_item_rows=[])
    draft = draft_rfq(_rfq(), FakeLLM([empty]), ref, 0.8)
    (line,) = draft.lines
    assert line.as_written == NO_LINES and line.needs_review
    assert "stub" not in line.flags and "unknown_customer" in line.flags
    assert not _checker()._validate_output(draft.to_output_dict(), "rfq_01_email")[0]


def test_rfq_level_flags_reach_every_line(ref):
    text = "Please quote 10 ea RS-0000-NOPE widgets"
    result = ExtractionResult(customer_hint=None, non_item_rows=["Thanks"], lines=[ExtractedLine(
        as_written="10 ea RS-0000-NOPE widgets", quantity=10, unit="ea", part_number_as_written="RS-0000-NOPE",
        description="widgets", flags=[], note="from the LLM")])
    draft = draft_rfq(_rfq(text=text), FakeLLM([result]), ref, 0.8)
    line = draft.lines[0]
    assert "unknown_customer" in line.flags and line.needs_review
    assert line.unit == "EA" and line.note.startswith("from the LLM")
    assert draft.non_item_rows == ["Thanks"]


def test_failed_llm_flags_lines(ref):
    draft = draft_rfq(_rfq(), FakeLLM(["not json", "still not json"]), ref, 0.8)
    assert all("llm_extraction_failed" in item.flags for item in draft.lines)


def test_one_failing_rfq_does_not_stop_the_others(tmp_path, ref):
    (tmp_path / "in").mkdir()
    for name in ("a_bad.txt", "b_good.txt"):
        (tmp_path / "in" / name).write_text("x")

    def loader(path, settings=None):
        if path.stem == "a_bad":
            raise RuntimeError("boom")
        return RFQInput(rfq_id=path.stem, uri=str(path), metadata={"needs_stub": True, "stub_reason": "r"})

    summaries = run(tmp_path / "in", tmp_path / "out", Settings(), None, ref, loader=loader)
    assert [s.rfq_id for s in summaries] == ["a_bad", "b_good"]
    bad = json.loads((tmp_path / "out" / "a_bad.json").read_text())
    assert bad["lines"][0]["flags"][0] == "pipeline_failed" and bad["lines"][0]["needs_review"]


def test_cli_end_to_end_without_llm(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ENABLE_LLM", "0")
    for key in ("AZ_OCR_APIKEY", "AZ_OCR_URL"):
        monkeypatch.delenv(key, raising=False)
    out = tmp_path / "out"
    assert main(["run", str(ROOT / "rfqs"), "--out", str(out), "--env-file", str(tmp_path / "none.env")]) == 0
    assert "rfq_06_messy" in capsys.readouterr().out
    checker = _checker()
    first = {}
    for stem in EXPECTED:
        data = json.loads((out / f"{stem}.json").read_text(encoding="utf-8"))
        fails, _ = checker._validate_output(data, stem)
        assert not fails, (stem, fails)
        first[stem] = data
    # deterministic with the LLM off
    main(["run", str(ROOT / "rfqs"), "--out", str(out), "--env-file", str(tmp_path / "none.env")])
    assert all(json.loads((out / f"{s}.json").read_text()) == first[s] for s in EXPECTED)
