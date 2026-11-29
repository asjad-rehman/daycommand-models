#!/usr/bin/env python3
"""Score a synthetic calendar command benchmark from two JSONL files."""

import argparse
import json
from pathlib import Path


def read_outputs(path):
    outputs = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        case_id = row["id"]
        if not isinstance(case_id, str) or not case_id or case_id in outputs:
            raise ValueError(f"{path}:{number}: invalid or duplicate case ID")
        outputs[case_id] = row["output"]
    return outputs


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    try:
        gold = read_outputs(args.gold)
        predictions = read_outputs(args.predictions)
        if not gold or any(not valid(output) for output in gold.values()):
            raise ValueError("Gold data must contain at least one fully structured output")
        if predictions.keys() - gold.keys():
            raise ValueError("Predictions contain unknown case IDs")
        counts = {"cases": len(gold), "valid": 0, "action_matches": 0, "full_matches": 0}
        for case_id, expected in gold.items():
            predicted = predictions.get(case_id)
            if valid(predicted):
                counts["valid"] += 1
                counts["action_matches"] += predicted["action"] == expected["action"]
                counts["full_matches"] += canonical(predicted) == canonical(expected)
        counts["full_match_rate"] = counts["full_matches"] / counts["cases"]
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
