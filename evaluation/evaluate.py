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


def evaluate(outputs_dir, answer_key_dir, rfq_ids, threshold):
    total = extracted = 0
    for rfq_id in rfq_ids:
        key = _load(Path(answer_key_dir) / f"{rfq_id}.json")
        out = _load(Path(outputs_dir) / f"{rfq_id}.json")
        out_by_line = {line.get("line"): line for line in out.get("lines", [])}
        for key_line in key["lines"]:
            total += 1
            extracted += _extracted_ok(key_line, out_by_line.get(key_line["line"]))
    return {"extraction_accuracy": extracted / total if total else 0.0}
