# Public evaluation protocol

This protocol is for a fresh, independently authored synthetic benchmark. The historical v3 record documents 101 full matches on 112 internal cases. A score from this protocol is a separate result.

1. Record the downloaded GGUF SHA-256, exact llama.cpp build, device and backend. Use greedy decoding (temperature zero), a fixed output budget and one prediction per case. Pin and publish your prompt, grammar and any normalization rules. The public artifact alone does not include the app's prompt and grammar.
2. Author fictional calendar commands and gold outputs without production events, user records or private benchmark examples. Freeze a JSON Lines test file before running the model. Define actions and required fields, use a fixed reference date and timezone, and include recurrence, relative edits, ambiguous references, cancellation and out-of-scope controls. Keep prompt development examples separate from scoring cases.
3. Record one line per prediction as an object with `id` and `output`. Use `null` for invalid or schema-rejected output. Preserve failures and timeouts in the denominator.
4. Run `python3 score.py gold.jsonl predictions.jsonl`. Gold lines have `id` and `output`; both use the same adapter output shape, with exactly `action` (string) and `fields` (object). For example, a fictional team choosing a create action could use `{"id":"demo-1","output":{"action":"create","fields":{"title":"Sample meeting","start":"2027-01-12T09:00:00-06:00"}}}`. Choose and publish your own schema before scoring.
5. Report valid outputs, correct actions and full matches. A full match requires the action and every normalized field to match the frozen gold object. Missing predictions count as failures. Publish denominators, category scores and common error classes. Keep calendar-provider synchronization and speech transcription outside this benchmark.

The scorer uses strict JSON comparison after object-key ordering. It performs no semantic normalization. Apply any disclosed normalization consistently before scoring.
