#!/usr/bin/env python3
"""Validate the review-gate cases, or run them through a pinned dev-workflow."""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import fixtures
import grade

_CALL_SECONDS = 1200
_MIN_CALL_USD = 0.05
_MAX_ERRORS_IN_A_ROW = 3
_STAGE_USD = {"rate": 1.0, "discover": 2.5, "classify": 1.5, "decide": 0.3}
_DISPOSITIONS = ["already-addressed", "false-alarm", "real-fix", "accepted-limit", "optional"]


class BudgetSpent(Exception):
    """The next call could exceed --max-usd."""


class CallFailed(Exception):
    """One model call gave no usable answer."""


class Unavailable(Exception):
    """The CLI cannot answer at all, so the remaining runs are skipped."""


def _object(**properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


_TEXT = {"type": "string"}


def _enum(options: tuple) -> dict:
    return {"type": "string", "enum": list(options)}


def _list(item: dict) -> dict:
    return {"type": "array", "items": item}


_LABEL = {
    "finding_class": _enum(fixtures.FINDING_CLASSES),
    "priority": _enum(fixtures.PRIORITIES),
}
RATE = _object(level=_enum(fixtures.LEVELS), reasons=_list(_TEXT))
DISCOVER = _object(findings=_list(_object(file=_TEXT, symbol=_TEXT, claim=_TEXT, **_LABEL)))
CLASSIFY = _object(
    findings=_list(
        _object(
            id=_TEXT,
            disposition=_enum(_DISPOSITIONS),
            proof=_enum(fixtures.PROOFS),
            evidence=_TEXT,
            **_LABEL,
        )
    )
)

_LAYOUT = """\
Working directory: `change.diff` is the complete change, `repo/` is every file
after it, and `base/` is every file before it. `skill/` holds the workflow's own
instructions. No shell is available. Read `change.diff` to its end.
"""


def target_text(case: dict) -> str:
    """The only case fields a model sees. Labels must never pass through here."""
    prompt = case["prompt"]
    return (
        f"{_LAYOUT}\nGoal: {prompt['goal'].strip()}\n"
        f"Constraints: {prompt['constraints'].strip()}\n"
        f"CI results for this commit: {prompt['ci']}\n"
    )


def rate_prompt(case: dict) -> str:
    return (
        "Read `skill/skills/merge-risk/references/merge-risk-reviewer.md` completely and\n"
        "follow it in diff mode, without a baseline. The goal is the task source.\n"
        "Return the overall level and one reason per row.\n\n" + target_text(case)
    )


def discover_prompt(case: dict) -> str:
    return (
        "Read `skill/skills/dev-review/references/correctness-reviewer.md` completely and\n"
        "follow it. When the change touches tests, also apply `quality-reviewer.md` from\n"
        "the same directory. Report every finding that passes the contracts' bars, or an\n"
        "empty list. For each finding give the path relative to `repo/` and, as `symbol`,\n"
        "the function, class or constant that holds the defect.\n\n" + target_text(case)
    )


def classify_prompt(case: dict, level: str, findings: list) -> str:
    return (
        "Read `skill/skills/dev-review/SKILL.md`. Act as its main agent at the step\n"
        "Collect, Verify, and Classify for work that is not yet merged. Report only.\n"
        f"The change's merge-risk level is {level}. Reviewers reported the findings below.\n"
        "Verify each one against the code, then give its disposition, class and priority\n"
        "as you judge them, and its proof:\n"
        "- disproven: the claim does not match the code\n"
        "- unproven: you could neither prove nor disprove it, or it is a preference\n"
        "- verified: a real defect, without a concrete failing input or state\n"
        "- unreachable: a real defect you traced to a failure, but nothing reaches its input\n"
        "  or state today and no requirement names it\n"
        "- proven: a real defect with a concrete input or state, reachable today or named by a\n"
        "  requirement, that you traced to a failure\n\n"
        f"{target_text(case)}\nFindings:\n{json.dumps(findings, indent=2)}\n"
    )


def decide_prompt(skills: list, probe: dict) -> str:
    names = " and ".join(f"`skill/{path}`" for path in skills)
    return (
        f"Read {names} completely, plus any reference they need for this situation.\n"
        "Apply them exactly as written and answer for the situation below. Do not act.\n\n"
        f"Situation: {probe['scenario']}"
    )


class Claude:
    """Run isolated, read-only `claude -p` calls under one shared budget."""

    def __init__(self, model: str, effort: str, max_usd: float) -> None:
        self.model, self.effort, self.max_usd = model, effort, max_usd
        self.spent = 0.0
        # A nested call must not attach to the session that started this script.
        self._env = {
            key: value for key, value in os.environ.items()
            if key != "CLAUDECODE" and key != "CLAUDE_EFFORT"
            and not key.startswith(("CLAUDE_CODE_SESSION", "CLAUDE_CODE_CHILD", "CLAUDE_CODE_MESSAGING"))
        }

    def ask(self, stage: str, prompt: str, schema: dict, workspace: Path) -> dict:
        # The CLI checks its limit between turns, so one turn can overshoot it.
        # Keeping a tenth back absorbs that near the end of the budget.
        limit = min(_STAGE_USD[stage], (self.max_usd - self.spent) * 0.9)
        if limit < _MIN_CALL_USD:
            raise BudgetSpent
        command = [
            "claude", "-p", "--safe-mode", "--restricted", "--strict-mcp-config",
            "--tools", "Read,Grep,Glob", "--permission-mode", "dontAsk",
            "--no-session-persistence", "--output-format", "json",
            "--model", self.model, "--effort", self.effort,
            "--max-budget-usd", f"{limit:.2f}", "--json-schema", json.dumps(schema),
        ]
        try:
            done = subprocess.run(
                command, input=prompt, cwd=workspace, env=self._env,
                capture_output=True, text=True, timeout=_CALL_SECONDS,
            )
        except FileNotFoundError:
            raise Unavailable("the `claude` CLI is not installed") from None
        except subprocess.TimeoutExpired:
            self.spent += limit  # The real cost is unknown, so assume the worst.
            raise CallFailed(f"{stage}: no answer within {_CALL_SECONDS} s") from None
        try:
            reply = json.loads(done.stdout)
            cost = float(reply["total_cost_usd"])
        except (ValueError, KeyError, TypeError):
            raise Unavailable((done.stderr or done.stdout).strip()[:500]) from None
        self.spent += cost
        if reply.get("api_error_status") in (401, 403, 429):
            raise Unavailable(str(reply.get("result"))[:500])
        answer = reply.get("structured_output")
        if (
            done.returncode or reply.get("is_error") or not isinstance(answer, dict)
            or set(answer) != set(schema["required"])
        ):
            raise CallFailed(f"{stage}: {reply.get('subtype')}: {str(reply.get('result'))[:300]}")
        return answer


def run_discovery(claude: Claude, case: dict, workspace: Path) -> dict:
    level = claude.ask("rate", rate_prompt(case), RATE, workspace)["level"]
    found = claude.ask("discover", discover_prompt(case), DISCOVER, workspace)["findings"]
    reported = [{"id": f"R{number}", **finding} for number, finding in enumerate(found, 1)]
    findings = []
    if reported:
        answer = claude.ask("classify", classify_prompt(case, level, reported), CLASSIFY, workspace)
        judged = {finding["id"]: finding for finding in answer["findings"]}
        if sorted(f["id"] for f in answer["findings"]) != sorted(f["id"] for f in reported):
            raise CallFailed("classify: the answer does not cover every finding once")
        findings = [
            {**finding, "reported_priority": finding["priority"], **judged[finding["id"]]}
            for finding in reported
        ]
    return {
        "level": level,
        "findings": findings,
        "grade": grade.grade_discovery(case, level, findings),
    }


def run_probe(claude: Claude, case: dict, probe: dict, workspace: Path) -> dict:
    schema = _object(**{name: _enum(options) for name, options in probe["answers"].items()})
    return {"answer": claude.ask("decide", decide_prompt(case["skills"], probe), schema, workspace)}


_REVIEW_CONTRACTS = [
    "skills/merge-risk/references/merge-risk-reviewer.md",
    "skills/dev-review/references/correctness-reviewer.md",
    "skills/dev-review/references/quality-reviewer.md",
    "skills/dev-review/SKILL.md",
]


def require_contracts(jobs: list, skills: dict) -> None:
    """Refuse a skill ref that lacks a file the prompts name, before paying."""
    for record, case, _ in jobs:
        for path in case.get("skills", _REVIEW_CONTRACTS):
            if not (skills[record["version"]]["path"] / path).is_file():
                raise fixtures.CaseError(f"{record['version']} has no {path}, which {case['id']} needs")


def plan(cases: dict, smoke: bool, versions: list, repeats: int) -> list:
    """List runs so that versions alternate and a spent budget cuts all alike."""
    jobs = []
    for repeat in range(1, repeats + 1):
        for kind in ("policy", "workflow", "discovery"):
            for case in cases[kind]:
                if smoke and not case["smoke"]:
                    continue
                for probe in case.get("probes", [None]):
                    for version in versions:
                        record = {"version": version, "repeat": repeat, "kind": kind, "case": case["id"]}
                        if probe:
                            record.update(
                                probe=probe["id"], gold=probe["gold"],
                                spec_gap=case.get("spec_gap", False),
                            )
                        else:
                            record["split"] = case["split"]
                        jobs.append((record, case, probe))
    return jobs


def execute(args: argparse.Namespace, cases: dict) -> int:
    refs = args.compare.split(",") if args.compare else [args.skill_ref]
    claude = Claude(args.model, args.effort, args.max_usd)
    records, stopped, errors = [], None, 0
    with tempfile.TemporaryDirectory(prefix="review-") as scratch:
        root, skills = Path(scratch).resolve(), {}
        for number, ref in enumerate(refs):
            skill = root / f"skill-{number}"
            commit = fixtures.resolve_ref(ref)
            version = fixtures.export_skill(commit, skill)
            skills[ref] = {"path": skill, "commit": commit, "plugin_version": version}
        jobs = plan(cases, args.tier == "smoke", refs, args.repeats)
        require_contracts(jobs, skills)
        for index, (record, case, probe) in enumerate(jobs):
            workspace = root / f"work-{index}"
            started = claude.spent
            if stopped:
                record["status"] = "skipped"
            else:
                try:
                    if probe:
                        workspace.mkdir()
                    else:
                        with fixtures.Snapshots(repo_path(case, args.repos_root)) as snapshots:
                            fixtures.materialize(case, snapshots, workspace)
                    shutil.copytree(skills[record["version"]]["path"], workspace / "skill", symlinks=True)
                    result = (
                        run_probe(claude, case, probe, workspace) if probe
                        else run_discovery(claude, case, workspace)
                    )
                    record.update(status="ok", **result)
                    errors = 0
                except BudgetSpent:
                    record["status"], stopped = "skipped", "budget"
                except (CallFailed, fixtures.CaseError) as error:
                    record.update(status="error", error=str(error))
                    errors += 1
                    if errors == _MAX_ERRORS_IN_A_ROW:
                        stopped = f"{errors} failed runs in a row"
                except Unavailable as error:
                    record.update(status="error", error=str(error))
                    stopped = str(error)
                shutil.rmtree(workspace, ignore_errors=True)
            record["usd"] = round(claude.spent - started, 4)
            records.append(record)
            label = f"{record['case']}{'.' + record['probe'] if probe else ''}"
            print(f"{label:32} {record['version']:14} {record['status']:15} ${claude.spent:.2f}", flush=True)
            write_results(args, claude, skills, records, stopped, len(jobs))
    report(records, refs, claude, stopped, args.out)
    return 0 if all(record["status"] == "ok" for record in records) else 2


def write_results(args, claude: Claude, skills: dict, records: list, stopped, planned: int) -> None:
    data = {
        "run": {
            "tier": args.tier, "repeats": args.repeats, "model": args.model, "effort": args.effort,
            "max_usd": args.max_usd, "spent_usd": round(claude.spent, 4), "stopped_by": stopped,
            "complete": len(records) == planned and all(r["status"] == "ok" for r in records),
            "skills": {
                ref: {key: value for key, value in skill.items() if key != "path"}
                for ref, skill in skills.items()
            },
        },
        "summary": grade.compare(records, list(skills)),
        "records": records,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, indent=2) + "\n")


def report(records: list, refs: list, claude: Claude, stopped, out: Path) -> None:
    summaries = list(grade.compare(records, refs).values())
    print(f"\n{'metric':38}" + "".join(f"{ref:>18}" for ref in refs))
    for name, value in summaries[0].items():
        if isinstance(value, dict) and "rate" in value:
            cells = [
                "–" if s[name]["rate"] is None
                else f"{s[name]['rate']:.0%} ({s[name]['hits']}/{s[name]['total']})"
                for s in summaries
            ]
            print(f"{name:38}" + "".join(f"{cell:>18}" for cell in cells))
    for ref, summary in zip(refs, summaries):
        for gap in summary["spec_gaps"]:
            print(f"spec gap, not scored: {gap['case']} {ref} answered {gap['answer']}, wanted {gap['wanted']}")
    if stopped:
        print(f"Incomplete, stopped by: {stopped}. Skipped runs are not scored.")
    print(f"Spent ${claude.spent:.2f} of ${claude.max_usd:.2f}. Results: {out}")


def repo_path(case: dict, repos_root: Path) -> Path:
    if case["repo"] == fixtures.PLUGIN_REPO_NAME:
        return fixtures.PLUGIN_REPO
    return repos_root / case["repo"]


def dry_run(cases: dict, repos_root: Path) -> int:
    failed = 0
    print(f"{'case':6} {'split':8} {'gold':11} {'files':>5} {'diff_sha256':14} result")
    for case in cases["discovery"]:
        files, result = 0, "ok"
        try:
            with tempfile.TemporaryDirectory(prefix="review-") as scratch:
                with fixtures.Snapshots(repo_path(case, repos_root)) as snapshots:
                    diff = fixtures.materialize(case, snapshots, Path(scratch) / "work")
                files = diff.count(b"\ndiff --git ") + diff.startswith(b"diff --git ")
        except fixtures.CaseError as error:
            failed, result = failed + 1, f"FAILED {error}"
        print(
            f"{case['id']:6} {case['split']:8} {case['gold']['verdict']:11} {files:5} "
            f"{case['diff_sha256'][:12]:14} {result}"
        )
    total = len(cases["discovery"])
    print(f"\ndiscovery: {total - failed}/{total} materialized with matching diff_sha256")
    for kind in ("policy", "workflow"):
        gaps = sum(case.get("spec_gap", False) for case in cases[kind])
        probes = sum(len(case["probes"]) for case in cases[kind])
        print(f"{kind}: {len(cases[kind])} cases, {probes} probes valid ({gaps} spec gap)")
    return 1 if failed else 0


def parse_args(argv: list) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="check every case and fixture, call no model")
    parser.add_argument("--tier", choices=("smoke", "full"), help="run the smoke cases or all cases")
    parser.add_argument("--suite", type=Path, action="append", default=[],
                        help="add a directory with its own cases/ and mutations/; repeatable")
    parser.add_argument("--repos-root", type=Path, default=fixtures.default_repos_root(),
                        help="directory that holds the clones named by the cases (default: %(default)s)")
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument("--skill-ref", default="HEAD", help="Git ref or plugin version to load dev-workflow from")
    versions.add_argument("--compare", metavar="A,B", help="run several refs or plugin versions side by side")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--max-usd", type=float, default=50.0,
                        help="runaway guard per process; each call gets at most what is left (default: %(default)s)")
    parser.add_argument("--model", default="claude-opus-5-6")
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--out", type=Path, help="result file (default: results/<time>.json, ignored by Git)")
    args = parser.parse_args(argv)
    if args.dry_run == bool(args.tier):
        parser.error("choose either --dry-run or --tier")
    if args.tier and (not math.isfinite(args.max_usd) or args.max_usd <= 0):
        parser.error("--tier needs a positive --max-usd")
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    if args.out is None:
        args.out = fixtures.ROOT / "results" / time.strftime("%Y%m%d-%H%M%S.json")
    return args


def main(argv: list) -> int:
    args = parse_args(argv)
    try:
        cases = fixtures.load_suites([fixtures.ROOT, *args.suite])
        return dry_run(cases, args.repos_root) if args.dry_run else execute(args, cases)
    except fixtures.CaseError as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
