#!/usr/bin/env python3
"""Score calendar-intent predictions against a frozen JSON Lines benchmark.

Gold lines hold "id", "output" and an optional "category"; prediction lines
hold "id" and "output". A valid output is exactly {"action": non-empty string,
"fields": object}. null or any other shape counts as invalid. EVALUATION.md
defines the protocol and the scoring rules.
"""

import argparse
import json
import math
from collections import Counter
from pathlib import Path

OUTCOMES = ("full_match", "field_mismatch", "wrong_action", "invalid", "missing")
FIELD_ERRORS = ("missing", "unexpected", "wrong_value")
Z_95 = 1.959963984540054


class DataError(ValueError):
    """A benchmark or prediction file that cannot be scored."""


def _reject_constant(name):
    raise ValueError(f"non-standard JSON constant {name}")


def _finite_float(text):
    number = float(text)
    if not math.isfinite(number):
        raise ValueError(f"number out of range: {text}")
    return number


def _unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def read_rows(path, check=None):
    """Read a JSON Lines file into {id: row}, rejecting anything ambiguous."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise DataError(f"{path}: cannot read: {error}") from None
    rows = {}
    # Split on "\n" only: str.splitlines() also breaks on U+2028, U+0085 and
    # other characters that JSON allows unescaped inside strings.
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        where = f"{path}:{number}"
        try:
            row = json.loads(
                line,
                object_pairs_hook=_unique_keys,
                parse_constant=_reject_constant,
                parse_float=_finite_float,
            )
        except (ValueError, RecursionError) as error:
            raise DataError(f"{where}: invalid JSON: {error}") from None
        if not isinstance(row, dict):
            raise DataError(f"{where}: expected a JSON object")
        case_id = row.get("id")
        if not isinstance(case_id, str) or not case_id:
            raise DataError(f'{where}: "id" must be a non-empty string')
        if case_id in rows:
            raise DataError(f"{where}: duplicate id {case_id!r}")
        if "output" not in row:
            raise DataError(f'{where}: missing "output"')
        if check:
            check(row, where)
        rows[case_id] = row
    return rows


def valid(output):
    return (
        isinstance(output, dict)
        and output.keys() == {"action", "fields"}
        and isinstance(output["action"], str)
        and bool(output["action"])
        and isinstance(output["fields"], dict)
    )


def canonical(output):
    return json.dumps(output, sort_keys=True, allow_nan=False)


def check_gold(row, where):
    if not valid(row["output"]):
        raise DataError(
            f'{where}: gold "output" must be '
            '{"action": non-empty string, "fields": object}'
        )
    if "category" in row and not (isinstance(row["category"], str) and row["category"]):
        raise DataError(f'{where}: "category" must be a non-empty string')


def compare_fields(expected, predicted):
    """Return {field: error kind} for every field that differs."""
    errors = {}
    for key in sorted(expected.keys() | predicted.keys()):
        if key not in predicted:
            errors[key] = "missing"
        elif key not in expected:
            errors[key] = "unexpected"
        elif canonical(predicted[key]) != canonical(expected[key]):
            errors[key] = "wrong_value"
    return errors


def classify(expected, row):
    """Return (outcome, field errors) for one case; the first failure wins."""
    if row is None:
        return "missing", {}
    predicted = row["output"]
    if not valid(predicted):
        return "invalid", {}
    if predicted["action"] != expected["action"]:
        return "wrong_action", {}
    errors = compare_fields(expected["fields"], predicted["fields"])
    return ("field_mismatch" if errors else "full_match"), errors


def wilson_interval(successes, total, z=Z_95):
    """Wilson score interval for a binomial proportion."""
    rate = successes / total
    denominator = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / denominator
    half_width = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total)) / denominator
    # The bounds are exactly 0 and 1 at the extremes; avoid rounding residue there.
    low = 0.0 if successes == 0 else center - half_width
    high = 1.0 if successes == total else center + half_width
    return [low, high]


def mcnemar_exact_p(candidate_only, baseline_only):
    """Two-sided exact McNemar test on the discordant pairs."""
    discordant = candidate_only + baseline_only
    if discordant == 0:
        return 1.0
    tail = sum(math.comb(discordant, k) for k in range(min(candidate_only, baseline_only) + 1))
    return min(1.0, 2 * tail / 2 ** discordant)


def summarize(outcomes):
    counts = Counter(outcomes)
    cases = len(outcomes)
    full = counts["full_match"]
    return {
        "cases": cases,
        "valid": cases - counts["missing"] - counts["invalid"],
        "action_matches": full + counts["field_mismatch"],
        "full_matches": full,
        "full_match_rate": full / cases,
        "full_match_rate_ci95": wilson_interval(full, cases),
    }


def evaluate(gold, predictions, baseline=None):
    """Score predictions, and optionally a baseline, against gold rows.

    Each argument maps case ids to rows as read_rows returns them. Returns the
    report and the per-case results in gold order.
    """
    if not gold:
        raise DataError("gold has no cases")
    for name, rows in (("predictions", predictions), ("baseline", baseline or {})):
        unknown = sorted(rows.keys() - gold.keys())
        if unknown:
            raise DataError(f"{name} contain unknown ids: {', '.join(unknown[:5])}")
    categorized = sum("category" in row for row in gold.values())
    if categorized not in (0, len(gold)):
        raise DataError("give every gold case a category, or none")

    results = []
    field_errors = {}
    for case_id, row in gold.items():
        outcome, errors = classify(row["output"], predictions.get(case_id))
        results.append({"id": case_id, "category": row.get("category"),
                        "outcome": outcome, "field_errors": errors})
        for field, kind in errors.items():
            field_errors.setdefault(field, dict.fromkeys(FIELD_ERRORS, 0))[kind] += 1

    outcomes = [result["outcome"] for result in results]
    counts = Counter(outcomes)
    report = summarize(outcomes)
    report["outcomes"] = {outcome: counts[outcome] for outcome in OUTCOMES}
    report["field_errors"] = dict(sorted(field_errors.items()))
    if categorized:
        by_category = {}
        for result in results:
            by_category.setdefault(result["category"], []).append(result["outcome"])
        report["categories"] = {name: summarize(by_category[name]) for name in sorted(by_category)}

    if baseline is not None:
        pairs = Counter()
        for result in results:
            expected = gold[result["id"]]["output"]
            ours = result["outcome"] == "full_match"
            theirs = classify(expected, baseline.get(result["id"]))[0] == "full_match"
            pairs[ours, theirs] += 1
        baseline_full = pairs[True, True] + pairs[False, True]
        report["baseline"] = {
            "full_matches": baseline_full,
            "full_match_rate": baseline_full / len(gold),
            "full_match_rate_ci95": wilson_interval(baseline_full, len(gold)),
            "both_match": pairs[True, True],
            "candidate_only": pairs[True, False],
            "baseline_only": pairs[False, True],
            "neither": pairs[False, False],
            "mcnemar_exact_p": mcnemar_exact_p(pairs[True, False], pairs[False, True]),
        }
    return report, results


def write_failures(path, gold, predictions, results):
    """Write each case that is not a full match, with both outputs, as JSON Lines."""
    lines = []
    for result in results:
        if result["outcome"] == "full_match":
            continue
        entry = {"id": result["id"]}
        if result["category"] is not None:
            entry["category"] = result["category"]
        entry["outcome"] = result["outcome"]
        if result["field_errors"]:
            entry["field_errors"] = result["field_errors"]
        entry["expected"] = gold[result["id"]]["output"]
        if result["id"] in predictions:
            entry["predicted"] = predictions[result["id"]]["output"]
        lines.append(json.dumps(entry, ensure_ascii=False) + "\n")
    try:
        # Lone surrogates can only occur inside JSON strings, where
        # backslashreplace writes them back as valid \uXXXX escapes.
        path.write_text("".join(lines), encoding="utf-8", errors="backslashreplace")
    except OSError as error:
        raise DataError(f"{path}: cannot write: {error}") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("gold", type=Path, help="frozen benchmark (JSON Lines)")
    parser.add_argument("predictions", type=Path, help="predictions to score (JSON Lines)")
    parser.add_argument("--baseline", type=Path, metavar="PATH",
                        help="predictions from another model version, for a paired comparison")
    parser.add_argument("--failures", type=Path, metavar="PATH",
                        help="write every case that is not a full match to PATH (JSON Lines)")
    args = parser.parse_args(argv)
    try:
        inputs = [path for path in (args.gold, args.predictions, args.baseline) if path]
        if args.failures and args.failures.resolve() in {path.resolve() for path in inputs}:
            raise DataError(f"{args.failures}: refusing to overwrite an input file")
        gold = read_rows(args.gold, check_gold)
        predictions = read_rows(args.predictions)
        baseline = read_rows(args.baseline) if args.baseline else None
        report, results = evaluate(gold, predictions, baseline)
        if args.failures:
            write_failures(args.failures, gold, predictions, results)
    except DataError as error:
        parser.exit(2, f"{parser.prog}: error: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
