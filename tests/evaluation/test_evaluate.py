"""Unit tests for evaluation.evaluate with synthetic answer keys / outputs in tmp_path."""

import json

import pytest

from evaluation.evaluate import evaluate

RFQ = "rfq_x"


def key_line(n, qty=5, unit="EA", part="RL1"):
    return {"line": n, "as_written": f"item {n}", "quantity": qty, "unit": unit,
            "expected_part_number": part, "match_method": "description", "flags": []}


def out_line(n, qty=5, unit="EA", part="RL1", confidence=0.9):
    return {"line": n, "as_written": f"item {n}", "quantity": qty, "unit": unit,
            "ridgeline_part_number": part, "match_method": "description" if part else None,
            "confidence": confidence, "needs_review": False, "flags": []}


def write(directory, lines, rfq_id=RFQ, customer_id="C1"):
    directory.mkdir(parents=True, exist_ok=True)
    data = {"rfq_id": rfq_id, "customer_id": customer_id, "lines": lines}
    (directory / f"{rfq_id}.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def dirs(tmp_path):
    return tmp_path / "outputs", tmp_path / "answer_key"


def run(dirs, threshold=0.8):
    outputs, key = dirs
    return evaluate(outputs, key, rfq_ids=[RFQ], threshold=threshold)


def test_extraction_accuracy_needs_matching_quantity_and_unit(dirs):
    outputs, key = dirs
    write(key, [key_line(1, qty=5), key_line(2, qty=3, unit="BX"), key_line(3), key_line(4, unit=None)])
    write(outputs, [out_line(1, qty=5), out_line(2, qty=3, unit="EA"), out_line(3, qty=7),
                    out_line(4, unit="CS")])
    result = run(dirs)
    # line 1 ok, line 2 wrong unit, line 3 wrong qty, line 4: key has no unit -> qty only -> ok
    assert result["extraction_accuracy"] == 0.5
