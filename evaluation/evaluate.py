"""Score pipeline outputs against the answer key and write evaluation/results.json.

This is the ONLY code in the repo that reads answer_key/. The pipeline (src/)
never imports or references it (tests/evaluation/test_answer_key_isolation.py).

Usage:
    python -m evaluation.evaluate [--outputs outputs] [--answer-key answer_key]
                                  [--out evaluation/results.json]

Scored RFQs: rfq_01_email, rfq_02_clearwater, rfq_03_tricounty (the ones with a key).

Alignment: each answer-key line (in order) is paired with the best still-unused
output line by `as_written` similarity (difflib.SequenceMatcher ratio on
lowercased, whitespace-collapsed text; accepted when >= 0.6). If either side has
no as_written, the unused output line with the same `line` number is used. So an
extra output line (e.g. a delivery note read as an item) costs one `extra_line`
mismatch and a precision hit if it proposes a part, but does not shift the
other lines. Unpaired key lines are `missing_line`. A missing
output file, an invalid one, or a missing line, counts as a miss for every metric; it never crashes.

Metrics (all in 0..1, pooled over all scored RFQs; 0.0 when the denominator is 0):
- extraction_accuracy: answer-key lines whose output line has the same quantity
  and, when the key gives a unit, the same unit (case-insensitive)
  / all answer-key lines.
- match_precision: output lines whose ridgeline_part_number equals the key's
  expected_part_number / output lines that propose a part number. All proposals
  count, whatever their confidence. A part proposed where the key expects none
  (or on a line the key does not have) is wrong.
- match_recall: answer-key lines with an expected_part_number that the output
  matched exactly / answer-key lines with an expected_part_number.
- threshold: MATCH_THRESHOLD from ridgeline.config.load_settings() (default 0.8).

additional_metrics:
- match_precision_at_threshold: match_precision over proposals with
  confidence >= threshold only (what would go through without a review).
- customer_id_accuracy: RFQs whose customer_id equals the key's / scored RFQs.
- the raw counts behind the metrics.

results.json also has `per_rfq` (the same metrics and counts per RFQ) and
`mismatches` (one entry per problem: rfq_id, line, problem, expected, got;
problem is missing_output, invalid_output (unreadable JSON), missing_line, quantity, unit, part_number or extra_line).
"""

import argparse
import json
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from ridgeline.config import load_settings

RFQ_IDS = ("rfq_01_email", "rfq_02_clearwater", "rfq_03_tricounty")
MIN_SIMILARITY = 0.6
COUNT_KEYS = ("key_lines", "extracted_ok", "expected_parts", "found_parts",
              "proposed", "proposed_ok", "confident", "confident_ok")


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _unit(value):
    return value.strip().upper() if isinstance(value, str) and value.strip() else None


def _ratio(num, den):
    return num / den if den else 0.0


def _norm(text):
    return re.sub(r"\s+", " ", text).strip().lower() if isinstance(text, str) and text.strip() else None


def _align(key_lines, out_lines):
    """{key index: output index}: best unused output by as_written similarity, else same line number."""
    pairs, used = {}, set()
    for ki, k in enumerate(key_lines):
        k_text = _norm(k.get("as_written"))
        best, best_ratio = None, MIN_SIMILARITY
        for oi, o in enumerate(out_lines):
            if oi in used:
                continue
            o_text = _norm(o.get("as_written"))
            if k_text is None or o_text is None:
                if best is None and o.get("line") == k.get("line"):
                    best = oi  # fallback; a similar-enough text below still wins
                continue
            ratio = SequenceMatcher(None, k_text, o_text).ratio()
            if ratio >= best_ratio:
                best, best_ratio = oi, ratio
        if best is not None:
            pairs[ki] = best
            used.add(best)
    return pairs


def _read_output(path: Path):
    """(output, problem): output is None with problem missing_output / invalid_output."""
    if not path.is_file():
        return None, "missing_output"
    try:
        out = _load(path)
    except (ValueError, OSError):  # JSONDecodeError and UnicodeDecodeError are ValueErrors
        return None, "invalid_output"
    if not isinstance(out, dict) or not isinstance(out.get("lines", []), list):
        return None, "invalid_output"
    return out, None


def _score_rfq(rfq_id, key, out, threshold, out_problem=None):
    """Counts and mismatches for one RFQ. `out` is None when the output is missing or invalid."""
    counts, mismatches = Counter(), []

    def miss(line, problem, expected=None, got=None):
        mismatches.append({"rfq_id": rfq_id, "line": line, "problem": problem,
                           "expected": expected, "got": got})

    if out is None:
        miss(None, out_problem)
    key_lines = key["lines"]
    out_lines = (out or {}).get("lines", [])
    pairs = _align(key_lines, out_lines)
    key_for_out = {oi: key_lines[ki] for ki, oi in pairs.items()}

    for ki, k in enumerate(key_lines):
        n = k["line"]
        o = out_lines[pairs[ki]] if ki in pairs else None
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

    for oi, o in enumerate(out_lines):
        part = o.get("ridgeline_part_number")
        if part:
            counts["proposed"] += 1
            ok = part == key_for_out.get(oi, {}).get("expected_part_number")
            counts["proposed_ok"] += ok
            if (o.get("confidence") or 0) >= threshold:
                counts["confident"] += 1
                counts["confident_ok"] += ok
        if oi not in key_for_out:
            miss(o.get("line"), "extra_line", None, o.get("as_written"))
    counts["customer_id_ok"] = out is not None and out.get("customer_id") == key.get("customer_id")
    return counts, mismatches


def _metrics(c):
    return {
        "extraction_accuracy": _ratio(c["extracted_ok"], c["key_lines"]),
        "match_precision": _ratio(c["proposed_ok"], c["proposed"]),
        "match_recall": _ratio(c["found_parts"], c["expected_parts"]),
    }


def evaluate(outputs_dir, answer_key_dir, rfq_ids, threshold):
    totals, per_rfq, mismatches = Counter(), {}, []
    for rfq_id in rfq_ids:
        key = _load(Path(answer_key_dir) / f"{rfq_id}.json")
        out, out_problem = _read_output(Path(outputs_dir) / f"{rfq_id}.json")
        counts, rfq_mismatches = _score_rfq(rfq_id, key, out, threshold, out_problem)
        totals.update(counts)
        mismatches.extend(rfq_mismatches)
        per_rfq[rfq_id] = {**_metrics(counts), "output_found": out is not None,
                           "customer_id_ok": bool(counts["customer_id_ok"]),
                           **{k: counts[k] for k in COUNT_KEYS}}
    return {
        "threshold": threshold,
        **_metrics(totals),
        "additional_metrics": {
            "match_precision_at_threshold": _ratio(totals["confident_ok"], totals["confident"]),
            "customer_id_accuracy": _ratio(totals["customer_id_ok"], len(rfq_ids)),
            **{k: totals[k] for k in COUNT_KEYS},
        },
        "per_rfq": per_rfq,
        "mismatches": mismatches,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Score outputs/ against answer_key/.")
    parser.add_argument("--outputs", default="outputs")
    parser.add_argument("--answer-key", default="answer_key")
    parser.add_argument("--out", default="evaluation/results.json")
    args = parser.parse_args(argv)

    results = evaluate(args.outputs, args.answer_key, RFQ_IDS, load_settings().MATCH_THRESHOLD)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: results[k] for k in ("threshold", "extraction_accuracy",
                                              "match_precision", "match_recall")}))
    print(f"{len(results['mismatches'])} mismatches; wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
