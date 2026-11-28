"""Unit tests for evaluation.evaluate with synthetic answer keys / outputs in tmp_path."""

import json

import pytest

from evaluation.evaluate import evaluate

RFQ = "rfq_x"


def key_line(n, qty=5, unit="EA", part="RL1", as_written=None):
    return {"line": n, "as_written": as_written or f"item {n}", "quantity": qty, "unit": unit,
            "expected_part_number": part, "match_method": "description", "flags": []}


def out_line(n, qty=5, unit="EA", part="RL1", confidence=0.9, as_written=None):
    return {"line": n, "as_written": as_written or f"item {n}", "quantity": qty, "unit": unit,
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


def test_precision_and_recall_on_part_numbers(dirs):
    outputs, key = dirs
    write(key, [key_line(1, part="RL1"), key_line(2, part="RL2"), key_line(3, part="RL3"),
                key_line(4, part=None)])
    write(outputs, [out_line(1, part="RL1"), out_line(2, part="RL9"), out_line(3, part=None),
                    out_line(4, part="RL4")])
    result = run(dirs)
    # proposals on lines 1, 2, 4; only line 1 correct (line 4 expects no part)
    assert result["match_precision"] == pytest.approx(1 / 3)
    # expected parts on lines 1, 2, 3; only line 1 found
    assert result["match_recall"] == pytest.approx(1 / 3)


def test_precision_is_zero_when_nothing_is_proposed(dirs):
    outputs, key = dirs
    write(key, [key_line(1)])
    write(outputs, [out_line(1, part=None)])
    result = run(dirs)
    assert result["match_precision"] == 0.0
    assert result["match_recall"] == 0.0


def test_missing_output_file_counts_as_misses(dirs):
    outputs, key = dirs
    write(key, [key_line(1), key_line(2)])
    outputs.mkdir(parents=True)
    result = run(dirs)
    assert result["extraction_accuracy"] == 0.0
    assert result["match_recall"] == 0.0
    assert any(m["problem"] == "missing_output" for m in result["mismatches"])


def test_report_has_threshold_per_rfq_and_precision_at_threshold(dirs):
    outputs, key = dirs
    write(key, [key_line(1, part="RL1"), key_line(2, part="RL2")])
    write(outputs, [out_line(1, part="RL1", confidence=0.95), out_line(2, part="RL9", confidence=0.5)])
    result = run(dirs, threshold=0.8)
    assert result["threshold"] == 0.8
    assert result["match_precision"] == 0.5
    extra = result["additional_metrics"]
    assert extra["match_precision_at_threshold"] == 1.0  # only line 1 is >= 0.8
    assert extra["customer_id_accuracy"] == 1.0
    per = result["per_rfq"][RFQ]
    assert per["match_precision"] == 0.5
    assert per["output_found"] is True
    assert per["key_lines"] == 2


def test_extra_output_line_does_not_shift_alignment(dirs):
    outputs, key = dirs
    texts = ["20 ea 6204-2RS bearings", "10 A42 v-belts", "3 boxes hex nuts 1/2-13"]
    write(key, [key_line(i, qty=i, part=f"RL{i}", as_written=t) for i, t in enumerate(texts, 1)])
    extra = out_line(1, qty=1, part=None, as_written="Deliver to Plant 2, dock closes 2pm")
    write(outputs, [extra] + [out_line(i + 1, qty=i, part=f"RL{i}", as_written=t)
                              for i, t in enumerate(texts, 1)])
    result = run(dirs)
    assert result["extraction_accuracy"] == 1.0
    assert result["match_precision"] == 1.0
    assert result["match_recall"] == 1.0
    assert [m["problem"] for m in result["mismatches"]] == ["extra_line"]


def test_invalid_json_output_counts_as_misses(dirs):
    outputs, key = dirs
    write(key, [key_line(1)])
    outputs.mkdir(parents=True)
    (outputs / f"{RFQ}.json").write_text("{not json", encoding="utf-8")
    result = run(dirs)
    assert result["extraction_accuracy"] == 0.0
    assert result["per_rfq"][RFQ]["output_found"] is False
    assert [m["problem"] for m in result["mismatches"]] == ["invalid_output"]
