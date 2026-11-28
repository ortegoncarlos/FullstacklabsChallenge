"""CLI: python -m evaluation.evaluate writes results.json; threshold comes from settings."""

import json

from evaluation.evaluate import RFQ_IDS, main


def test_cli_writes_results_json_with_threshold_from_settings(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("MATCH_THRESHOLD", "0.7")
    key = tmp_path / "key"
    key.mkdir()
    for rfq_id in RFQ_IDS:
        line = {"line": 1, "as_written": "x", "quantity": 1, "unit": "EA",
                "expected_part_number": "RL1", "match_method": "description", "flags": []}
        (key / f"{rfq_id}.json").write_text(json.dumps({"rfq_id": rfq_id, "customer_id": "C1",
                                                        "lines": [line]}))
    out = tmp_path / "eval" / "results.json"

    assert main(["--outputs", str(tmp_path / "none"), "--answer-key", str(key), "--out", str(out)]) == 0

    data = json.loads(out.read_text())
    assert data["threshold"] == 0.7
    assert set(data["per_rfq"]) == set(RFQ_IDS)
    assert data["extraction_accuracy"] == 0.0
