import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import score  # noqa: E402


def out(action, **fields):
    return {"action": action, "fields": fields}


class ScoreTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, rows=None, text=None, encoding="utf-8"):
        path = self.dir / name
        if text is None:
            text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        path.write_bytes(text.encode(encoding))
        return path

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "score.py"), *map(str, args)],
            capture_output=True, text=True, encoding="utf-8",
        )

    def score(self, gold_rows, prediction_rows, *extra):
        gold = self.write("gold.jsonl", gold_rows)
        predictions = self.write("predictions.jsonl", prediction_rows)
        result = self.run_cli(gold, predictions, *extra)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_rejected(self, gold_text, prediction_text, message):
        gold = self.write("gold.jsonl", text=gold_text)
        predictions = self.write("predictions.jsonl", text=prediction_text)
        result = self.run_cli(gold, predictions)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn(message, result.stderr)
        return result.stderr


GOLD = [
    {"id": "a", "output": out("create", title="Standup", start="2027-01-12T09:00:00-06:00")},
    {"id": "b", "output": out("delete", target="Dentist")},
    {"id": "c", "output": out("update", target="Review", shift_minutes=60)},
    {"id": "d", "output": out("unsupported")},
]


class OutcomeTests(ScoreTestCase):
    def test_perfect_predictions(self):
        report = self.score(GOLD, GOLD)
        self.assertEqual(report["full_matches"], 4)
        self.assertEqual(report["full_match_rate"], 1.0)
        self.assertEqual(report["full_match_rate_ci95"][1], 1.0)
        self.assertEqual(report["field_errors"], {})
        self.assertNotIn("categories", report)

    def test_outcome_classes(self):
        predictions = [
            {"id": "a", "output": {"fields": {"start": "2027-01-12T09:00:00-06:00", "title": "Standup"},
                                   "action": "create"}},
            {"id": "b", "output": out("update", target="Dentist")},
            {"id": "c", "output": None},
        ]
        report = self.score(GOLD, predictions)
        self.assertEqual(report["outcomes"], {
            "full_match": 1, "field_mismatch": 0, "wrong_action": 1, "invalid": 1, "missing": 1,
        })
        self.assertEqual(
            {key: report[key] for key in ("cases", "valid", "action_matches", "full_matches")},
            {"cases": 4, "valid": 2, "action_matches": 1, "full_matches": 1},
        )

    def test_malformed_outputs_are_invalid(self):
        shapes = [[], "create", 3, {"action": "create"}, {"action": "", "fields": {}},
                  {"action": "create", "fields": []}, {"action": 1, "fields": {}},
                  {"action": "create", "fields": {}, "extra": True}]
        gold = [{"id": str(i), "output": out("create")} for i in range(len(shapes))]
        predictions = [{"id": str(i), "output": shape} for i, shape in enumerate(shapes)]
        report = self.score(gold, predictions)
        self.assertEqual(report["outcomes"]["invalid"], len(shapes))

    def test_field_error_kinds(self):
        gold = [{"id": "a", "output": out("create", title="Sync", start="09:00", duration=30)}]
        predictions = [{"id": "a", "output": out("create", title="Sync", start="10:00", room="4")}]
        report = self.score(gold, predictions, "--failures", self.dir / "failures.jsonl")
        self.assertEqual(report["outcomes"]["field_mismatch"], 1)
        self.assertEqual(report["field_errors"], {
            "duration": {"missing": 1, "unexpected": 0, "wrong_value": 0},
            "room": {"missing": 0, "unexpected": 1, "wrong_value": 0},
            "start": {"missing": 0, "unexpected": 0, "wrong_value": 1},
        })

    def test_field_errors_skip_wrong_actions(self):
        gold = [{"id": "a", "output": out("create", title="Sync")}]
        predictions = [{"id": "a", "output": out("delete", target="Sync")}]
        self.assertEqual(self.score(gold, predictions)["field_errors"], {})

    def test_comparison_is_strict_json(self):
        cases = [(1, 1.0), (True, 1), ("1", 1), (None, False), ([1, 2], [2, 1]), ("Sync", "sync")]
        gold = [{"id": str(i), "output": out("set", value=a)} for i, (a, _) in enumerate(cases)]
        predictions = [{"id": str(i), "output": out("set", value=b)} for i, (_, b) in enumerate(cases)]
        self.assertEqual(self.score(gold, predictions)["full_matches"], 0)

    def test_nested_key_order_is_ignored(self):
        gold = [{"id": "a", "output": out("create", recurrence={"frequency": "weekly", "interval": 2})}]
        predictions = [{"id": "a", "output": out("create", recurrence={"interval": 2, "frequency": "weekly"})}]
        self.assertEqual(self.score(gold, predictions)["full_matches"], 1)

    def test_categories(self):
        gold = [dict(row, category=category) for row, category in zip(GOLD, ["create", "edit", "edit", "control"])]
        report = self.score(gold, [GOLD[0], GOLD[1]])
        self.assertEqual(list(report["categories"]), ["control", "create", "edit"])
        self.assertEqual(report["categories"]["edit"]["cases"], 2)
        self.assertEqual(report["categories"]["edit"]["full_matches"], 1)
        self.assertEqual(report["categories"]["control"]["full_match_rate"], 0.0)

    def test_extra_keys_are_ignored(self):
        gold = [dict(GOLD[0], input="Add standup Tuesday at 9", notes="demo")]
        predictions = [dict(GOLD[0], raw="{...}", latency_ms=812)]
        self.assertEqual(self.score(gold, predictions)["full_matches"], 1)

    def test_example_files(self):
        result = self.run_cli(ROOT / "examples" / "gold.jsonl", ROOT / "examples" / "predictions.jsonl")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["outcomes"], {
            "full_match": 2, "field_mismatch": 2, "wrong_action": 1, "invalid": 1, "missing": 1,
        })
        self.assertEqual(sorted(report["field_errors"]), ["duration_minutes", "location", "recurrence"])


class FailuresFileTests(ScoreTestCase):
    def test_failures_file_lists_each_failed_case(self):
        failures = self.dir / "failures.jsonl"
        gold = [dict(row, category="all") for row in GOLD]
        predictions = [GOLD[0], {"id": "b", "output": None}, {"id": "c", "output": out("update", target="Review")}]
        self.score(gold, predictions, "--failures", failures)
        entries = [json.loads(line) for line in failures.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(e["id"], e["outcome"]) for e in entries],
                         [("b", "invalid"), ("c", "field_mismatch"), ("d", "missing")])
        self.assertEqual(entries[1]["field_errors"], {"shift_minutes": "missing"})
        self.assertIsNone(entries[0]["predicted"])
        self.assertNotIn("predicted", entries[2])
        self.assertEqual(entries[2]["expected"], GOLD[3]["output"])
        self.assertEqual(entries[2]["category"], "all")

    def test_failures_file_survives_lone_surrogates(self):
        failures = self.dir / "failures.jsonl"
        gold = [{"id": "a", "output": out("create", title="Sync")}]
        prediction = '{"id": "a", "output": {"action": "create", "fields": {"title": "\\ud800"}}}\n'
        result = self.run_cli(self.write("gold.jsonl", gold), self.write("predictions.jsonl", text=prediction),
                              "--failures", failures)
        self.assertEqual(result.returncode, 0, result.stderr)
        entry = json.loads(failures.read_text(encoding="utf-8"))
        self.assertEqual(entry["predicted"]["fields"]["title"], "\ud800")

    def test_refuses_to_overwrite_inputs(self):
        gold = self.write("gold.jsonl", GOLD)
        predictions = self.write("predictions.jsonl", GOLD)
        before = predictions.read_bytes()
        result = self.run_cli(gold, predictions, "--failures", predictions)
        self.assertEqual(result.returncode, 2)
        self.assertIn("refusing to overwrite", result.stderr)
        self.assertEqual(predictions.read_bytes(), before)


class BaselineTests(ScoreTestCase):
    def test_paired_counts(self):
        gold = [{"id": str(i), "output": out("create", n=i)} for i in range(10)]
        right = [{"id": str(i), "output": out("create", n=i)} for i in range(10)]
        wrong = [{"id": str(i), "output": out("create", n=-1)} for i in range(10)]
        candidate = right[:8] + wrong[8:]          # 0-7 right
        baseline = wrong[:2] + right[2:9] + wrong[9:]  # 2-8 right
        baseline_path = self.write("baseline.jsonl", baseline)
        report = self.score(gold, candidate, "--baseline", baseline_path)
        self.assertEqual(report["full_matches"], 8)
        paired = report["baseline"]
        self.assertEqual(
            {key: paired[key] for key in ("full_matches", "both_match", "candidate_only", "baseline_only", "neither")},
            {"full_matches": 7, "both_match": 6, "candidate_only": 2, "baseline_only": 1, "neither": 1},
        )
        self.assertAlmostEqual(paired["mcnemar_exact_p"], 1.0)

    def test_baseline_unknown_ids_rejected(self):
        gold = self.write("gold.jsonl", GOLD)
        baseline = self.write("baseline.jsonl", [{"id": "zzz", "output": None}])
        result = self.run_cli(gold, gold, "--baseline", baseline)
        self.assertEqual(result.returncode, 2)
        self.assertIn("baseline contain unknown ids: zzz", result.stderr)


class StatisticsTests(unittest.TestCase):
    def test_wilson_interval(self):
        low, high = score.wilson_interval(101, 112)
        self.assertAlmostEqual(low, 0.83265, places=4)
        self.assertAlmostEqual(high, 0.94427, places=4)
        self.assertEqual(score.wilson_interval(0, 10)[0], 0.0)
        self.assertEqual(score.wilson_interval(10, 10)[1], 1.0)
        z2 = score.Z_95 ** 2
        self.assertAlmostEqual(score.wilson_interval(0, 1)[1], z2 / (1 + z2))
        self.assertAlmostEqual(score.wilson_interval(1, 1)[0], 1 / (1 + z2))

    def test_mcnemar_exact(self):
        self.assertEqual(score.mcnemar_exact_p(0, 0), 1.0)
        self.assertAlmostEqual(score.mcnemar_exact_p(0, 6), 2 / 64)
        self.assertAlmostEqual(score.mcnemar_exact_p(5, 1), 2 * (1 + 6) / 64)
        self.assertEqual(score.mcnemar_exact_p(3, 3), 1.0)
        self.assertLess(score.mcnemar_exact_p(0, 2000), 1e-300)


class ParsingTests(ScoreTestCase):
    GOLD_TEXT = '{"id": "a", "output": {"action": "create", "fields": {}}}\n'

    def test_unicode_line_separators_inside_strings(self):
        for char in ("\u2028", "\u2029", "\u0085"):
            row = {"id": "a", "output": out("create", title=f"Sync{char}notes")}
            self.assertEqual(self.score([row], [row])["full_matches"], 1, repr(char))

    def test_bom_crlf_and_blank_lines(self):
        gold = self.write("gold.jsonl", text="\ufeff" + self.GOLD_TEXT.replace("\n", "\r\n") + "\r\n\n")
        predictions = self.write("predictions.jsonl", text="\n" + self.GOLD_TEXT)
        result = self.run_cli(gold, predictions)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["full_matches"], 1)

    def test_rejections(self):
        good = self.GOLD_TEXT
        cases = [
            (good, '{"id": "zzz", "output": null}\n', "predictions contain unknown ids: zzz"),
            (good + good, "", "gold.jsonl:2: duplicate id 'a'"),
            (good, '{"id": "a", "output": {"action": "a", "action": "b", "fields": {}}}\n',
             "predictions.jsonl:1: invalid JSON: duplicate key 'action'"),
            (good, '{"id": "a", "output": {"action": "a", "fields": {"n": NaN}}}\n', "non-standard JSON constant NaN"),
            (good, '{"id": "a", "output": {"action": "a", "fields": {"n": -Infinity}}}\n', "-Infinity"),
            (good, '{"id": "a", "output": {"action": "a", "fields": {"n": 1e400}}}\n', "number out of range: 1e400"),
            (good, '["a", null]\n', "predictions.jsonl:1: expected a JSON object"),
            (good, '{"id": "a"}\n', 'predictions.jsonl:1: missing "output"'),
            (good, '{"id": 7, "output": null}\n', '"id" must be a non-empty string'),
            (good, '{"id": "a", "output": null\n', "predictions.jsonl:1: invalid JSON"),
            ('{"id": "a", "output": null}\n', "", 'gold.jsonl:1: gold "output" must be'),
            ('{"id": "a", "category": "", "output": {"action": "a", "fields": {}}}\n', "",
             '"category" must be a non-empty string'),
            ('{"id": "a", "category": "x", "output": {"action": "a", "fields": {}}}\n'
             '{"id": "b", "output": {"action": "a", "fields": {}}}\n', "", "give every gold case a category, or none"),
            ("\n", "", "gold has no cases"),
        ]
        for gold_text, prediction_text, message in cases:
            with self.subTest(message=message):
                self.assert_rejected(gold_text, prediction_text, message)

    def test_invalid_utf8_rejected(self):
        gold = self.write("gold.jsonl", text=self.GOLD_TEXT)
        predictions = self.dir / "predictions.jsonl"
        predictions.write_bytes(b'{"id": "a", "output": "\xff"}\n')
        result = self.run_cli(gold, predictions)
        self.assertEqual(result.returncode, 2)
        self.assertIn("predictions.jsonl: cannot read", result.stderr)

    def test_missing_file(self):
        result = self.run_cli(self.dir / "nope.jsonl", self.dir / "nope2.jsonl")
        self.assertEqual(result.returncode, 2)
        self.assertIn("nope.jsonl: cannot read", result.stderr)


if __name__ == "__main__":
    unittest.main()
