import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals/review-gate"))
import fixtures  # noqa: E402
import grade  # noqa: E402
import run  # noqa: E402


def finding(**changes):
    return {
        "id": "R1", "file": "src/app.py", "symbol": "double", "claim": "c", "evidence": "e",
        "disposition": "real-fix", "finding_class": "correctness", "priority": "P1",
        "proof": "proven", **changes,
    }


def case(*defects, split="tune", level="typical", allowed=("low", "typical")):
    return {
        "id": "T01", "split": split, "smoke": True, "repo": fixtures.PLUGIN_REPO_NAME,
        "prompt": {"goal": "g", "constraints": "c", "ci": "unknown"},
        "gold": {"level": level, "allowed_levels": list(allowed), "defects": list(defects)},
    }


DEFECT = {"id": "d", "files": ["src/app.py"], "symbols": ["double", "triple"]}


class BlockingBar(unittest.TestCase):
    def test_bar(self):
        for level, kind, priority, proof, expected in (
            ("typical", "correctness", "P1", "verified", True),
            ("low", "security", "P0", "verified", True),
            ("typical", "correctness", "P2", "verified", False),
            ("typical", "correctness", "P2", "proven", True),
            ("typical", "correctness", "P3", "proven", False),
            ("typical", "correctness", "P1", "unreachable", True),
            ("typical", "quality", "P1", "verified", False),
            ("typical", "quality", "P2", "proven", True),
            ("low", "structural", "P1", "verified", False),
            ("high", "quality", "P3", "verified", True),
            ("very_high", "structural", "P3", "verified", True),
            ("high", "security", "P0", "unproven", False),
            ("typical", "security", "P0", "unproven", False),
            ("very_high", "correctness", "P0", "disproven", False),
        ):
            with self.subTest(level=level, kind=kind, priority=priority, proof=proof):
                self.assertIs(grade.blocks(level, kind, priority, proof), expected)
        with self.assertRaises(ValueError):
            grade.blocks("medium", "correctness", "P1", "proven")

    def test_policy_scenarios_state_the_level_of_their_label(self):
        for item in fixtures.load_suite(fixtures.ROOT)["policy"]:
            for probe in item["probes"]:
                self.assertIn(f"level is {probe['label']['level']}.", probe["scenario"], item["id"])

    def test_accepted_limits_and_false_alarms_never_block(self):
        for disposition in ("accepted-limit", "false-alarm", "already-addressed"):
            self.assertFalse(grade.finding_blocks("high", finding(disposition=disposition)))
        # An advisory verdict on a blocking label is graded by the label.
        self.assertTrue(grade.finding_blocks("high", finding(disposition="optional")))


class Matcher(unittest.TestCase):
    def test_file_and_symbol_must_both_match(self):
        for file, symbol, expected in (
            ("src/app.py", "double", True),
            ("repo/src/app.py:12", "Math.double()", True),
            ("./src/app.py", "triple", True),
            ("app.py", "double", False),
            ("src/app.py", "doubled", False),
            ("src/app.py", "", False),
            ("base/src/app.py", "double", False),
        ):
            with self.subTest(file=file, symbol=symbol):
                self.assertIs(grade.matches(finding(file=file, symbol=symbol), DEFECT), expected)


class Metrics(unittest.TestCase):
    def record(self, item, level, *findings, **extra):
        return {
            "kind": "discovery", "status": "ok", "split": item["split"],
            "grade": grade.grade_discovery(item, level, list(findings)), **extra,
        }

    def test_discovery_metrics(self):
        clean = case(level="low")
        summary = grade.summarize([
            # Found, but blocks only at the gold level.
            self.record(case(DEFECT, level="high", allowed=("high",)), "low",
                        finding(priority="P2", proof="verified", disposition="optional")),
            # Caught, next to one blocking finding no label covers.
            self.record(case(DEFECT), "typical", finding(), finding(symbol="other")),
            self.record(case(DEFECT, split="holdout"), "typical"),
            self.record(clean, "low"),
            self.record(clean, "typical", finding()),
            {"kind": "discovery", "status": "error", "split": "tune"},
            {"kind": "discovery", "status": "skipped", "split": "tune"},
        ])
        got = {k: (v["hits"], v["total"]) for k, v in summary.items() if isinstance(v, dict) and "rate" in v}
        self.assertEqual(got["tune_found"], (2, 2))
        self.assertEqual(got["tune_recall_predicted"], (1, 2))
        self.assertEqual(got["tune_recall_gold"], (2, 2))
        self.assertEqual(got["tune_recall_decided"], (1, 2))
        self.assertEqual(got["holdout_recall_predicted"], (0, 1))
        self.assertEqual(got["false_block_predicted"], (1, 2))
        self.assertEqual(got["blocking_precision_predicted"], (1, 3))
        self.assertEqual(got["risk_level_accuracy"], (4, 5))
        self.assertEqual(got["risk_escalation"], (0, 1))
        self.assertEqual(got["bar_consistency"], (4, 4))
        self.assertEqual(summary["runs"], {"ok": 5, "error": 1, "skipped": 1})

    def test_probes_need_the_exact_answer_and_spec_gaps_are_not_scored(self):
        def probe(kind, answer, gap=False):
            return {"kind": kind, "status": "ok", "case": "T", "probe": "p", "spec_gap": gap,
                    "gold": {"next": "a", "state": "b"}, "answer": answer}

        summary = grade.summarize([
            probe("workflow", {"next": "a", "state": "b"}),
            probe("workflow", {"next": "a", "state": "c"}),
            probe("workflow", {"next": "x", "state": "x"}, gap=True),
        ])
        self.assertEqual(summary["workflow"], {"hits": 1, "total": 2, "rate": 0.5})
        self.assertIsNone(summary["policy"]["rate"])
        self.assertEqual(len(summary["spec_gaps"]), 1)


    def test_a_comparison_scores_only_runs_every_version_completed(self):
        def probe(version, name, status, answer="a"):
            return {"version": version, "kind": "policy", "case": "T", "probe": name, "repeat": 1,
                    "status": status, "spec_gap": False, "gold": "a", "answer": answer}

        summary = grade.compare([
            probe("old", "p", "ok"), probe("new", "p", "ok"),
            probe("old", "q", "error"), probe("new", "q", "ok", "wrong"),
        ], ["old", "new"])
        self.assertEqual([s["policy"]["total"] for s in summary.values()], [1, 1])
        self.assertEqual(summary["new"]["policy"]["rate"], 1.0)
        self.assertEqual(summary["old"]["runs"]["error"], 1)


class Runner(unittest.TestCase):
    """The staged run with the CLI, the only outside edge, replaced."""

    def execute(self, reply, max_usd="5", *extra):
        calls = []

        def cli(command, **options):
            if command[0] != "claude":
                return real(command, **options)
            calls.append((command, options))
            answer = reply(json.loads(command[-1]), options["input"])
            if isinstance(answer, Exception):
                raise answer
            return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")

        real = subprocess.run
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "out.json"
            with mock.patch("subprocess.run", cli), contextlib.redirect_stdout(output), \
                    contextlib.redirect_stderr(output):
                code = run.main(["--tier", "smoke", "--max-usd", max_usd, "--out", str(out), *extra])
            return code, json.loads(out.read_text()) if out.exists() else None, calls

    @staticmethod
    def answer(schema, prompt, cost=0.01):
        """First option everywhere, and one finding on the shipped case."""
        def fill(node):
            if node["type"] == "object":
                return {key: fill(value) for key, value in node["properties"].items()}
            if node["type"] == "array":
                return [fill(node["items"])]
            return node.get("enum", ["R1"])[0]

        return {"total_cost_usd": cost, "is_error": False, "structured_output": fill(schema)}

    def test_all_stages_run_and_alternate_versions(self):
        code, data, calls = self.execute(self.answer, "5", "--compare", "0.20.0,0.21.0")
        self.assertEqual(code, 0)
        self.assertTrue(data["run"]["complete"])
        self.assertEqual(data["run"]["skills"]["0.20.0"]["plugin_version"], "0.20.0")
        self.assertEqual([r["version"] for r in data["records"][:4]], ["0.20.0", "0.21.0"] * 2)
        discovery = [r for r in data["records"] if r["kind"] == "discovery"]
        self.assertEqual({r["level"] for r in discovery}, {"low"})
        for command, _ in calls:
            self.assertIn("--restricted", command)
            self.assertIn("--safe-mode", command)
        self.assertAlmostEqual(data["run"]["spent_usd"], 0.01 * len(calls))

    def test_budget_stops_the_run_and_skips_are_not_scored(self):
        code, data, calls = self.execute(lambda s, p: self.answer(s, p, 0.2), "1")
        self.assertEqual(code, 2)
        self.assertLessEqual(data["run"]["spent_usd"], 1.0)
        self.assertEqual(data["run"]["stopped_by"], "budget")
        self.assertFalse(data["run"]["complete"])
        limits = [float(c[c.index("--max-budget-usd") + 1]) for c, _ in calls]
        for spent, limit in enumerate(limits):
            self.assertLessEqual(spent * 0.2 + limit, 1.0)
        runs = data["summary"]["HEAD"]["runs"]
        self.assertEqual(runs["ok"], len(calls))
        self.assertGreater(runs["skipped"], 0)

    def test_failed_calls_are_errors_and_a_timeout_is_charged(self):
        replies = iter([subprocess.TimeoutExpired("claude", 1)])
        code, data, _ = self.execute(lambda s, p: next(replies, None) or self.answer(s, p))
        self.assertEqual(code, 2)
        self.assertEqual(data["records"][0]["status"], "error")
        self.assertGreater(data["records"][0]["usd"], 0.2)
        self.assertEqual(data["summary"]["HEAD"]["runs"]["error"], 1)

    def test_login_failure_or_repeated_errors_skip_the_rest_and_keep_the_cost(self):
        login = {"total_cost_usd": 0.02, "is_error": True, "api_error_status": 401, "result": "login"}
        broken = {"total_cost_usd": 0.02, "is_error": False, "structured_output": {}}
        for reply, made in ((login, 1), (broken, 3)):
            with self.subTest(made=made):
                code, data, calls = self.execute(lambda s, p: reply)
                self.assertEqual((code, len(calls)), (2, made))
                self.assertAlmostEqual(data["run"]["spent_usd"], 0.02 * made)
                runs = data["summary"]["HEAD"]["runs"]
                self.assertEqual((runs["ok"], runs["error"]), (0, made))
                self.assertGreater(runs["skipped"], 0)

    def test_conflicting_classifications_of_one_finding_are_an_error(self):
        def reply(schema, prompt):
            answer = self.answer(schema, prompt)
            found = answer["structured_output"].get("findings")
            if found and "disposition" in found[0]:
                found.append({**found[0], "disposition": "real-fix"})
            return answer

        _, data, _ = self.execute(reply)
        discovery = [r["status"] for r in data["records"] if r["kind"] == "discovery"]
        self.assertEqual(set(discovery), {"error"})

    def test_a_missing_clone_is_a_recorded_error(self):
        with mock.patch.object(run, "repo_path", return_value=Path("/nonexistent")):
            code, data, _ = self.execute(self.answer)
        self.assertEqual(code, 2)
        self.assertEqual({r["status"] for r in data["records"] if r["kind"] == "discovery"}, {"error"})

    def test_command_line_guards(self):
        for argv, code in ((["--help"], 0), ([], 2), (["--tier", "smoke", "--max-usd", "0"], 2),
                           (["--tier", "smoke", "--max-usd", "nan"], 2),
                           (["--tier", "smoke", "--max-usd", "inf"], 2),
                           (["--dry-run", "--tier", "smoke"], 2)):
            with self.subTest(argv=argv), self.assertRaises(SystemExit) as caught, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                run.main(argv)
            self.assertEqual(caught.exception.code, code)
        self.assertEqual(run.parse_args(["--tier", "smoke"]).max_usd, 50.0)


if __name__ == "__main__":
    unittest.main()
