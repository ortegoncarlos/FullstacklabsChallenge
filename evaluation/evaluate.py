import json
from pathlib import Path


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _unit(value):
    return value.strip().upper() if isinstance(value, str) and value.strip() else None


def _extracted_ok(key, out) -> bool:
    if out is None or out.get("quantity") != key["quantity"]:
        return False
    return key.get("unit") is None or _unit(out.get("unit")) == _unit(key["unit"])


def _ratio(num, den):
    return num / den if den else 0.0


def evaluate(outputs_dir, answer_key_dir, rfq_ids, threshold):
    total = extracted = proposed = proposed_ok = expected = found = 0
    for rfq_id in rfq_ids:
        key = _load(Path(answer_key_dir) / f"{rfq_id}.json")
        out = _load(Path(outputs_dir) / f"{rfq_id}.json")
        key_by_line = {line["line"]: line for line in key["lines"]}
        out_by_line = {line.get("line"): line for line in out.get("lines", [])}
        for n, key_line in key_by_line.items():
            out_line = out_by_line.get(n)
            total += 1
            extracted += _extracted_ok(key_line, out_line)
            if key_line.get("expected_part_number"):
                expected += 1
                found += bool(out_line) and out_line.get("ridgeline_part_number") == key_line["expected_part_number"]
        for n, out_line in out_by_line.items():
            part = out_line.get("ridgeline_part_number")
            if part:
                proposed += 1
                proposed_ok += part == key_by_line.get(n, {}).get("expected_part_number")
    return {
        "extraction_accuracy": _ratio(extracted, total),
        "match_precision": _ratio(proposed_ok, proposed),
        "match_recall": _ratio(found, expected),
    }
