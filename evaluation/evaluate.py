import json
from collections import Counter
from pathlib import Path


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _unit(value):
    return value.strip().upper() if isinstance(value, str) and value.strip() else None


def _ratio(num, den):
    return num / den if den else 0.0


def _score_rfq(rfq_id, key, out):
    """Counts and mismatches for one RFQ. `out` is None when the output file is missing."""
    counts, mismatches = Counter(), []

    def miss(line, problem, expected=None, got=None):
        mismatches.append({"rfq_id": rfq_id, "line": line, "problem": problem,
                           "expected": expected, "got": got})

    if out is None:
        miss(None, "missing_output")
    key_by_line = {line["line"]: line for line in key["lines"]}
    out_by_line = {line.get("line"): line for line in (out or {}).get("lines", [])}

    for n, k in key_by_line.items():
        o = out_by_line.get(n)
        counts["key_lines"] += 1
        expected_part = k.get("expected_part_number")
        counts["expected_parts"] += bool(expected_part)
        if o is None:
            if out is not None:
                miss(n, "missing_line", k.get("as_written"))
            continue
        qty_ok = o.get("quantity") == k["quantity"]
        unit_ok = k.get("unit") is None or _unit(o.get("unit")) == _unit(k["unit"])
        if not qty_ok:
            miss(n, "quantity", k["quantity"], o.get("quantity"))
        if not unit_ok:
            miss(n, "unit", k["unit"], o.get("unit"))
        counts["extracted_ok"] += qty_ok and unit_ok
        got_part = o.get("ridgeline_part_number")
        if expected_part and got_part == expected_part:
            counts["found_parts"] += 1
        elif got_part != expected_part:
            miss(n, "part_number", expected_part, got_part)

    for n, o in out_by_line.items():
        part = o.get("ridgeline_part_number")
        if part:
            counts["proposed"] += 1
            counts["proposed_ok"] += part == key_by_line.get(n, {}).get("expected_part_number")
        if n not in key_by_line:
            miss(n, "extra_line", None, o.get("as_written"))
    return counts, mismatches


def evaluate(outputs_dir, answer_key_dir, rfq_ids, threshold):
    totals, mismatches = Counter(), []
    for rfq_id in rfq_ids:
        key = _load(Path(answer_key_dir) / f"{rfq_id}.json")
        out_path = Path(outputs_dir) / f"{rfq_id}.json"
        out = _load(out_path) if out_path.is_file() else None
        counts, rfq_mismatches = _score_rfq(rfq_id, key, out)
        totals.update(counts)
        mismatches.extend(rfq_mismatches)
    return {
        "extraction_accuracy": _ratio(totals["extracted_ok"], totals["key_lines"]),
        "match_precision": _ratio(totals["proposed_ok"], totals["proposed"]),
        "match_recall": _ratio(totals["found_parts"], totals["expected_parts"]),
        "mismatches": mismatches,
    }
