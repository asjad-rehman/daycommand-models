# Public evaluation protocol

Use this protocol to benchmark a DayCommand model release on an independently authored synthetic set. The v3 record of 101 full matches in 112 cases came from private data and a private harness. A score from this protocol is a separate result and can't be compared with it.

## 1. Pin the setup

Record the GGUF SHA-256, the llama.cpp commit, the device and the backend. Use greedy decoding (temperature 0), a fixed output budget and one prediction per case. Publish your prompt, any grammar and any normalization rules. The release doesn't include the app's prompt or grammar.

## 2. Freeze the benchmark

Author fictional commands and gold outputs. Don't use production events, user records or private benchmark examples. Fix a reference date and time zone, and define and publish your actions and required fields. Cover creation, recurrence, relative edits, ambiguous references, cancellation and out-of-scope controls. Give out-of-scope controls an explicit gold action such as `unsupported`, because `null` always counts as a failure. Keep prompt-development examples out of the scored set.

Freeze the file before running any model, and publish its SHA-256. Each line is one JSON object:

| Key | Required | Contents |
| --- | --- | --- |
| `id` | Yes | Unique, non-empty string |
| `output` | Yes | Gold intent: `{"action": non-empty string, "fields": object}` |
| `category` | On every case or none | Non-empty string, used for category scores |
| Any other key, such as `input` | No | Ignored by the scorer; available to your harness |

```json
{"id": "demo-1", "category": "create", "input": "Add a planning session Tuesday at 9am", "output": {"action": "create", "fields": {"title": "Planning session", "start": "2027-01-12T09:00:00-06:00"}}}
```

## 3. Record predictions

Write one line per case with `id` and `output`. Convert the model's native reply to the `{"action", "fields"}` shape with a published adapter. Write `null` for a reply that doesn't parse, fails your schema or times out. A case with no line counts as `missing`. An id that isn't in the gold file is an error.

## 4. Score

```bash
python3 score.py gold.jsonl predictions.jsonl --failures failures.jsonl
```

`--failures` writes each case that isn't a full match, with both outputs, for error analysis. To compare two model versions on the same frozen set:

```bash
python3 score.py gold.jsonl candidate.jsonl --baseline previous.jsonl
```

[examples/](examples/gold.jsonl) holds a fictional seven-case set that shows the file formats; try `python3 score.py examples/gold.jsonl examples/predictions.jsonl`. Its reference time is 2027-01-11T08:00:00-06:00 (America/Chicago). It isn't a benchmark.

## 5. Report

- The gold file's SHA-256 and the setup from step 1.
- Cases, valid outputs, correct actions and full matches, with denominators.
- The full-match rate with its 95% interval, overall and for each category.
- Outcome counts and the fields that fail most often.
- For a version comparison, the paired counts and the McNemar p-value, not only the change in rate.

Keep speech transcription and calendar-provider synchronization outside this benchmark.

## Scoring rules

Each case gets one outcome, the first that applies:

| Outcome | Meaning |
| --- | --- |
| `missing` | No prediction line |
| `invalid` | `output` is `null` or isn't exactly `{"action": non-empty string, "fields": object}` |
| `wrong_action` | Valid output with a different action |
| `field_mismatch` | Right action, but at least one field differs |
| `full_match` | The action and every field match |

- Valid outputs are cases minus `missing` and `invalid`. Correct actions are `full_match` plus `field_mismatch`.
- Values compare as parsed JSON with object keys sorted. Types and values must match exactly: `1` differs from `1.0`, `true` from `1` and `"Sync"` from `"sync"`, and array order counts. The scorer does no semantic normalization, so apply any disclosed normalization in your adapter.
- Field errors are counted for `field_mismatch` cases: `missing` when the gold intent has a field the prediction lacks, `unexpected` when the prediction adds one, and `wrong_value`.
- Intervals are 95% Wilson score intervals. The paired comparison counts the cases each file fully matches and runs a two-sided exact McNemar test on the cases only one of them matches.
- Files are UTF-8 JSON Lines. A byte-order mark and CRLF line endings are accepted. Invalid JSON, `NaN`, `Infinity`, out-of-range numbers, duplicate keys, duplicate ids and lines that aren't objects are rejected with the file and line. Any such error exits with status 2 and prints no report.

## Report fields

`score.py` prints one JSON object:

| Key | Contents |
| --- | --- |
| `cases`, `valid`, `action_matches`, `full_matches` | Counts over all gold cases |
| `full_match_rate`, `full_match_rate_ci95` | Full-match rate and its 95% interval |
| `outcomes` | Count for each outcome |
| `field_errors` | For each field: `missing`, `unexpected` and `wrong_value` counts |
| `categories` | The counts, rate and interval for each category, when the gold file has categories |
| `baseline` | With `--baseline`: the baseline's `full_matches`, rate and interval; the paired counts `both_match`, `candidate_only`, `baseline_only` and `neither`; and `mcnemar_exact_p` |

## Sample size

The v3 record of 101 in 112 has a 95% interval of 83.3% to 94.4%. At a similar rate, about 400 cases narrow the interval to roughly ±3 points. Versions scored on the same set can differ by a few cases from chance alone, so compare them with `--baseline` rather than by subtracting rates.
