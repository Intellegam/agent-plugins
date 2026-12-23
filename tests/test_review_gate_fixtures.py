import contextlib
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals/review-gate"))
import fixtures  # noqa: E402
import run  # noqa: E402


CASE = """\
id: T01
split: tune
smoke: false
repo: sample
base: "{base}"
head: "{head}"
{mutation}diff_sha256: "{digest}"
prompt:
  goal: >
    Return the doubled value.
  constraints: None beyond the goal.
  ci: unknown
gold:
  verdict: must_block
  level: typical
  allowed_levels: [low, typical]
  defects:
    - id: wrong-factor
      files: [app.py]
      symbols: [double]
      finding_class: correctness
      priority: P2
      proof: proven
  why: The factor is wrong.
"""


class SyntheticSuite(unittest.TestCase):
    """A two-commit repository and one case that points at it."""

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.repo = self.root / "sample"
        self.repo.mkdir()
        self.git("init", "--quiet")
        self.base = self.commit("def double(x):\n    return x + x\n", "secret history")
        self.head = self.commit("def double(x):\n    return x * 2\n", "gold label in a message")
        self.suite = self.root / "suite"
        (self.suite / "cases/discovery").mkdir(parents=True)
        (self.suite / "mutations").mkdir()

    def git(self, *args):
        identity = {f"GIT_{role}_{key}": value for role in ("AUTHOR", "COMMITTER")
                    for key, value in (("NAME", "Test"), ("EMAIL", "test@example.com"))}
        return subprocess.check_output(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=self.repo, text=True, env={**os.environ, **identity},
        )

    def commit(self, source, message):
        (self.repo / "app.py").write_text(source)
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def write_case(self, digest="0" * 64, mutation="", **replace):
        text = CASE.format(base=self.base, head=self.head, digest=digest, mutation=mutation)
        for old, new in replace.items():
            self.assertIn(old, text)
            text = text.replace(old, new)
        (self.suite / "cases/discovery/T01.yaml").write_text(text)

    def load(self):
        return fixtures.load_suite(self.suite)["discovery"][0]

    def digest(self):
        """The hash the materializer reports for a case with a wrong one."""
        with fixtures.Snapshots(self.repo) as snapshots:
            with self.assertRaisesRegex(fixtures.CaseError, "diff_sha256 is") as caught:
                fixtures.diff_of(self.load(), snapshots)
        return str(caught.exception).split("diff_sha256 is ")[1][:64]

    def materialize(self):
        target = self.root / "work"
        with fixtures.Snapshots(self.repo) as snapshots:
            fixtures.materialize(self.load(), snapshots, target)
        return target


class Materializer(SyntheticSuite):
    def test_snapshot_has_both_trees_and_no_history(self):
        self.write_case()
        self.write_case(self.digest())
        target = self.materialize()
        self.assertIn("x + x", (target / "base/app.py").read_text())
        self.assertIn("x * 2", (target / "repo/app.py").read_text())
        self.assertEqual(
            sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()),
            ["base/app.py", "change.diff", "repo/app.py"],
        )
        diff = (target / "change.diff").read_bytes()
        self.assertEqual(hashlib.sha256(diff).hexdigest(), self.load()["diff_sha256"])
        self.assertNotIn(b"message", diff)

    def test_mutation_changes_the_snapshot_and_leaves_the_repository_alone(self):
        patch = self.git("diff", self.head, self.base).replace("+    return x + x", "+    return x * 3")
        (self.suite / "mutations/T01.patch").write_text(patch)
        self.write_case(mutation="mutation: T01.patch\n")
        self.write_case(self.digest(), mutation="mutation: T01.patch\n")
        objects = self.git("count-objects")
        self.assertIn("x * 3", (self.materialize() / "repo/app.py").read_text())
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("count-objects"), objects)

    def test_user_git_config_does_not_change_the_hash(self):
        self.write_case()
        expected = self.digest()
        config = self.root / "gitconfig"
        config.write_text("[diff]\n\tnoprefix = true\n\tcontext = 9\n\talgorithm = histogram\n")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config)}):
            self.assertEqual(self.digest(), expected)

    def test_unknown_commit_names_the_fetch_command(self):
        self.write_case(**{self.head: "1" * 40})
        with fixtures.Snapshots(self.repo) as snapshots:
            with self.assertRaisesRegex(fixtures.CaseError, "fetch origin 1111"):
                fixtures.diff_of(self.load(), snapshots)

    def test_gold_symbol_must_exist_in_the_head_file(self):
        self.write_case()
        self.write_case(self.digest(), **{"[double]": "[triple]"})
        with self.assertRaisesRegex(fixtures.CaseError, "lacks .'triple'"):
            self.materialize()

    def test_this_harness_is_stripped_from_the_trees_and_the_diff(self):
        for name in ("evals/review-gate/cases/discovery/x.yaml", "tests/test_review_gate_x.py"):
            path = self.repo / name
            path.parent.mkdir(parents=True)
            path.write_text("gold: base\n")
        (self.repo / "tests/test_app.py").write_text("kept\n")
        self.base = self.commit("def double(x):\n    return x + x\n", "add harness")
        (self.repo / "evals/review-gate/cases/discovery/x.yaml").write_text("gold: head\n")
        self.head = self.commit("def double(x):\n    return x * 2\n", "change harness")
        self.write_case()
        self.write_case(self.digest())
        target = self.materialize()
        self.assertEqual(
            sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()),
            ["base/app.py", "base/tests/test_app.py", "change.diff", "repo/app.py", "repo/tests/test_app.py"],
        )
        diff = (target / "change.diff").read_text()
        self.assertIn("x * 2", diff)
        self.assertNotIn("gold", diff)

    def test_a_snapshot_with_eval_labels_is_refused(self):
        labels = self.repo / "qa/cases/discovery/x.yaml"
        labels.parent.mkdir(parents=True)
        labels.write_text("gold: secret\n")
        self.head = self.commit("def double(x):\n    return x * 2 \n", "add labels")
        self.write_case()
        self.write_case(self.digest())
        with self.assertRaisesRegex(fixtures.CaseError, "would show x.yaml"):
            self.materialize()

    def test_dry_run_reports_a_hash_mismatch_and_fails(self):
        self.write_case()
        good = self.digest()
        total = len(fixtures.load_suite(fixtures.ROOT)["discovery"]) + 1
        for digest, code, passed in ((good, 0, total), ("0" * 64, 1, total - 1)):
            self.write_case(digest)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = run.main(["--dry-run", "--suite", str(self.suite), "--repos-root", str(self.root)])
            self.assertEqual(result, code, output.getvalue())
            self.assertIn(f"{passed}/{total} materialized", output.getvalue())


class CaseValidation(SyntheticSuite):
    def test_broken_cases_are_rejected(self):
        for replace, error in (
            ({"must_block": "must_pass"}, "only a must_block case has defects"),
            ({"[low, typical]": "[low]"}, "gold level is not allowed"),
            ({"tune\nsmoke: false": "holdout\nsmoke: true"}, "holdout case cannot be in the smoke"),
            ({"doubled value": "doubled value (mutant)"}, "contains 'mutant'"),
            ({"ci: unknown": "ci: see PR 12"}, "contains 'PR'"),
            ({"  ci: unknown\n": ""}, "missing .'ci'"),
            ({"split: tune": "split: tune\nhint: easy"}, "unknown .'hint'"),
            ({"priority: P2": "priority: P5"}, "'P5' is not one of"),
            ({"id: T01": "id: T02"}, "id must match the file name"),
            ({"smoke: false": 'smoke: "false"'}, "expected true or false"),
            ({"ci: unknown": "ci: true"}, "must be a string"),
            ({"proof: proven": "proof: verified"}, "does not block at level low"),
        ):
            with self.subTest(error=error):
                self.write_case(**replace)
                with self.assertRaisesRegex(fixtures.CaseError, error):
                    self.load()

    def test_model_prompts_carry_no_label(self):
        self.write_case()
        case = self.load()
        case["gold"]["why"] = case["split"] = case["id"] = "LABEL"
        finding = {"id": "R1", "file": "app.py", "symbol": "double", "claim": "c"}
        for prompt in (
            run.rate_prompt(case), run.discover_prompt(case), run.classify_prompt(case, "low", [finding]),
        ):
            self.assertIn("Return the doubled value.", prompt)
            for label in ("LABEL", "wrong-factor", "must_block", self.head):
                self.assertNotIn(label, prompt)
        probe = {"id": "LABEL", "scenario": "One situation.", "gold": "LABEL", "label": "LABEL"}
        prompt = run.decide_prompt(["skills/x.md"], probe)
        self.assertIn("One situation.", prompt)
        self.assertNotIn("LABEL", prompt)

    def test_policy_answer_must_follow_from_its_label(self):
        source = (fixtures.ROOT / "cases/policy/P01.yaml").read_text()
        (self.suite / "cases/policy").mkdir()
        (self.suite / "cases/policy/P01.yaml").write_text(source.replace("proof: verified", "proof: proven"))
        with self.assertRaisesRegex(fixtures.CaseError, "the label means blocks"):
            self.load()
        (self.suite / "cases/policy/P01.yaml").write_text(source.replace("[blocks, advisory]", "[1, 2]"))
        with self.assertRaisesRegex(fixtures.CaseError, "different string options"):
            self.load()


class YamlSubset(unittest.TestCase):
    def test_reads_the_supported_shapes(self):
        self.assertEqual(
            fixtures.parse_yaml(
                "# note\na: 1\nb: true\nc: [x, 'y z', \"1\"]\nd:\n  - k: v # note\n    t: >\n      one\n      two\n"
                "  - k: w\n    t: |\n      one\n\n        two\ne:\n  - plain text\nf: []\n"
            ),
            {
                "a": 1, "b": True, "c": ["x", "y z", "1"],
                "d": [{"k": "v", "t": "one two\n"}, {"k": "w", "t": "one\n\n  two\n"}],
                "e": ["plain text"], "f": [],
            },
        )

    def test_rejects_what_yaml_would_read_differently(self):
        for text in (
            "a: yes", "a: 1.0", "a: 012", "a: 1e5", "a: null", "a: b: c", "a: *x", "a: {b: c}",
            "a:\n", "a: 1\na: 2", "a: 1\n  b: 2", "a:\n  - b\n c: 1", "\ta: 1", "- a\nb: 1", "",
        ):
            with self.subTest(text=text), self.assertRaises(fixtures.CaseError):
                fixtures.parse_yaml(text)

    def test_agrees_with_pyyaml_on_every_case(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed")
        for path in (fixtures.ROOT / "cases").rglob("*.yaml"):
            with self.subTest(path=path.name):
                self.assertEqual(fixtures.parse_yaml(path.read_text()), yaml.safe_load(path.read_text()))


class ShippedCases(unittest.TestCase):
    def test_shipped_cases_and_mutations_are_valid(self):
        cases = fixtures.load_suite(fixtures.ROOT)
        self.assertTrue(all(cases.values()))
        self.assertEqual([c["id"] for c in cases["workflow"] if c.get("spec_gap")], [])
        used = {case["mutation"].name for case in cases["discovery"] if "mutation" in case}
        self.assertEqual(used, {path.name for path in (fixtures.ROOT / "mutations").iterdir()})

    def test_shipped_discovery_fixture_materializes(self):
        for case in fixtures.load_suite(fixtures.ROOT)["discovery"]:
            self.assertEqual(case["repo"], fixtures.PLUGIN_REPO_NAME, "CI has no other clone")
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as work:
                with fixtures.Snapshots(fixtures.PLUGIN_REPO) as snapshots:
                    fixtures.materialize(case, snapshots, Path(work) / "work")

    def test_skill_files_named_by_prompts_must_exist(self):
        jobs = run.plan(fixtures.load_suite(fixtures.ROOT), False, ["HEAD"], 1)
        with tempfile.TemporaryDirectory() as work:
            skill = Path(work) / "skill"
            fixtures.export_skill(fixtures.resolve_ref("HEAD"), skill)
            run.require_contracts(jobs, {"HEAD": {"path": skill}})
            (skill / "skills/merge-risk/references/merge-risk-reviewer.md").unlink()
            with self.assertRaisesRegex(fixtures.CaseError, "HEAD has no skills/merge-risk/ref"):
                run.require_contracts(jobs, {"HEAD": {"path": skill}})

    def test_released_versions_resolve_to_their_commit(self):
        with tempfile.TemporaryDirectory() as work:
            self.assertEqual(fixtures.export_skill(fixtures.resolve_ref("0.20.0"), Path(work) / "skill"), "0.20.0")
        with self.assertRaisesRegex(fixtures.CaseError, "9.9.9"):
            fixtures.resolve_ref("9.9.9")


if __name__ == "__main__":
    unittest.main()
