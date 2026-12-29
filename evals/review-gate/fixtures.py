"""Load eval cases and materialize their fixtures. Standard library only."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import grade

ROOT = Path(__file__).resolve().parent
PLUGIN_REPO = ROOT.parents[1]
PLUGIN_REPO_NAME = "agent-plugins"
PLUGIN_PATH = "plugins/dev-workflow"
# This harness and its tests hold the labels, so no snapshot may show them.
HARNESS_PATHS = ("evals/review-gate", "tests/test_review_gate_*.py")

LEVELS = ("low", "typical", "high", "very_high")
PRIORITIES = ("P0", "P1", "P2", "P3")
FINDING_CLASSES = ("correctness", "security", "quality", "structural")
PROOFS = ("disproven", "unproven", "verified", "unreachable", "proven")

SHA = re.compile(r"[0-9a-f]{40}")
DIFF_HASH = re.compile(r"[0-9a-f]{64}")
# Words that would tell the model what a case expects.
LEAKS = re.compile(
    r"\b(gold|holdout|must_block|must_pass|mutant|mutation|pre-fix|spec.gap|eval|fixture|PR|pull request)\b"
    r"|#\d+",
    re.IGNORECASE,
)


class CaseError(ValueError):
    """A case file or fixture is invalid."""


# --- YAML subset -----------------------------------------------------------
# CI installs no packages, so cases use a strict subset of YAML: nested block
# mappings and lists, quoted or plain scalars, flow lists of scalars, comments,
# and `|` / `>` blocks. Anything else is an error, never a silent misread.

_KEY = re.compile(r"([A-Za-z_][\w-]*):(?: +(.*))?$")
_PLAIN = re.compile(r"[A-Za-z0-9_./(<$][^#]*$")
_AMBIGUOUS = re.compile(r"(?i:yes|no|on|off|y|n|~)$|[+-]?[\d.][\d_.:eExXoO+-]*$")


def parse_yaml(text: str) -> object:
    lines = []
    for number, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise CaseError(f"line {number}: tab indentation")
        lines.append((number, len(raw) - len(raw.lstrip(" ")), raw.strip(), raw))
    value, end = _block(lines, _skip(lines, 0), 0)
    if _skip(lines, end) != len(lines):
        raise CaseError(f"line {lines[_skip(lines, end)][0]}: unexpected indentation")
    return value


def _skip(lines: list, at: int) -> int:
    while at < len(lines) and (not lines[at][2] or lines[at][2].startswith("#")):
        at += 1
    return at


def _block(lines: list, at: int, indent: int) -> tuple:
    if at >= len(lines):
        raise CaseError("empty document or value")
    is_list = lines[at][2].startswith("- ")
    result = [] if is_list else {}
    while at < len(lines) and lines[at][1] == indent and lines[at][2].startswith("- ") == is_list:
        number, _, body, raw = lines[at]
        if is_list:
            item = body[2:].lstrip()
            if _KEY.match(item):
                # `- key: value` opens a mapping indented to the key.
                inner = indent + len(body) - len(item)
                lines[at] = (number, inner, item, " " * inner + item)
                value, at = _block(lines, at, inner)
            else:
                value, at = _scalar(item, number), at + 1
            result.append(value)
        else:
            match = _KEY.match(body)
            if not match:
                raise CaseError(f"line {number}: expected `key: value`")
            key, rest = match.group(1), match.group(2) or ""
            if key in result:
                raise CaseError(f"line {number}: duplicate key {key}")
            if rest in ("|", ">"):
                result[key], at = _text(lines, at + 1, indent, rest)
            elif rest and not rest.startswith("#"):
                result[key], at = _scalar(rest, number), at + 1
            else:
                child = _skip(lines, at + 1)
                if child >= len(lines) or lines[child][1] <= indent:
                    raise CaseError(f"line {number}: {key} has no value")
                result[key], at = _block(lines, child, lines[child][1])
        at = _skip(lines, at)
    if at < len(lines) and lines[at][1] >= indent and (lines[at][1] > indent or not is_list):
        raise CaseError(f"line {lines[at][0]}: unexpected indentation or mixed block")
    return result, at


def _text(lines: list, at: int, indent: int, style: str) -> tuple:
    body = []
    while at < len(lines) and (not lines[at][2] or lines[at][1] > indent):
        body.append(lines[at])
        at += 1
    while body and not body[-1][2]:
        body.pop()
    if not body:
        raise CaseError("empty text block")
    margin = body[0][1]
    if any(line[2] and line[1] < margin for line in body):
        raise CaseError(f"line {body[0][0]}: uneven text block")
    if style == ">":
        if any(not line[2] or line[1] != margin for line in body):
            raise CaseError(f"line {body[0][0]}: `>` holds one evenly indented paragraph")
        return " ".join(line[2] for line in body) + "\n", at
    return "\n".join(line[3][margin:].rstrip() for line in body) + "\n", at


def _scalar(text: str, number: int) -> object:
    quoted = re.fullmatch(r"\"([^\"\\]*)\"(?:\s+#.*)?|'([^']*)'(?:\s+#.*)?", text)
    if quoted:
        return quoted.group(1) if quoted.group(1) is not None else quoted.group(2)
    text = re.sub(r"\s+#.*$", "", text)
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        return [_scalar(part.strip(), number) for part in inner.split(",")] if inner else []
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"0|[1-9]\d*", text):
        return int(text)
    if _AMBIGUOUS.match(text) or not _PLAIN.match(text) or ": " in text or text.endswith(":"):
        raise CaseError(f"line {number}: quote this value: {text}")
    if text in ("null", "Null", "NULL", "True", "TRUE", "False", "FALSE"):
        raise CaseError(f"line {number}: quote this value: {text}")
    return text


# --- Cases -----------------------------------------------------------------


def _fields(where: str, value: object, required: set, optional: set = frozenset()) -> None:
    if not isinstance(value, dict):
        raise CaseError(f"{where}: expected a mapping")
    missing, extra = required - set(value), set(value) - required - optional
    if missing or extra:
        raise CaseError(f"{where}: missing {sorted(missing)}, unknown {sorted(extra)}")


def _one_of(where: str, value: object, allowed: tuple) -> None:
    if value not in allowed:
        raise CaseError(f"{where}: {value!r} is not one of {list(allowed)}")


def _no_leak(where: str, *texts: str) -> None:
    for text in texts:
        if not isinstance(text, str):
            raise CaseError(f"{where}: model-facing text must be a string, not {text!r}")
        if found := LEAKS.search(text):
            raise CaseError(f"{where}: model-facing text contains {found.group(0)!r}")


def _flag(where: str, value: object) -> None:
    if not isinstance(value, bool):
        raise CaseError(f"{where}: expected true or false")


def _validate_discovery(case: dict) -> None:
    name = case["id"]
    _fields(
        name,
        case,
        {"id", "split", "smoke", "repo", "base", "head", "diff_sha256", "prompt", "gold"},
        {"mutation"},
    )
    _one_of(f"{name}.split", case["split"], ("tune", "holdout"))
    _flag(f"{name}.smoke", case["smoke"])
    if case["smoke"] and case["split"] == "holdout":
        raise CaseError(f"{name}: a holdout case cannot be in the smoke tier")
    for key in ("base", "head"):
        if not SHA.fullmatch(str(case[key])):
            raise CaseError(f"{name}.{key}: need a full commit SHA")
    if not DIFF_HASH.fullmatch(str(case["diff_sha256"])):
        raise CaseError(f"{name}.diff_sha256: need a SHA-256")
    _fields(f"{name}.prompt", case["prompt"], {"goal", "constraints", "ci"})
    _no_leak(name, *case["prompt"].values())
    gold = case["gold"]
    _fields(f"{name}.gold", gold, {"verdict", "level", "allowed_levels", "defects", "why"})
    _one_of(f"{name}.verdict", gold["verdict"], ("must_block", "must_pass"))
    for level in [gold["level"], *gold["allowed_levels"]]:
        _one_of(f"{name}.level", level, LEVELS)
    if gold["level"] not in gold["allowed_levels"]:
        raise CaseError(f"{name}: gold level is not allowed")
    if bool(gold["defects"]) != (gold["verdict"] == "must_block"):
        raise CaseError(f"{name}: only a must_block case has defects")
    for defect in gold["defects"]:
        _fields(
            f"{name}.defect",
            defect,
            {"id", "files", "symbols", "finding_class", "priority", "proof"},
        )
        _validate_label(f"{name}.{defect['id']}", defect)
        if not defect["files"] or not defect["symbols"]:
            raise CaseError(f"{name}.{defect['id']}: no files or symbols")
        for level in gold["allowed_levels"]:
            if not _label_blocks(level, defect):
                raise CaseError(f"{name}.{defect['id']}: does not block at level {level}")


def _validate_label(where: str, label: dict) -> None:
    _one_of(f"{where}.finding_class", label["finding_class"], FINDING_CLASSES)
    _one_of(f"{where}.priority", label["priority"], PRIORITIES)
    _one_of(f"{where}.proof", label["proof"], PROOFS)


def _label_blocks(level: str, label: dict) -> bool:
    return grade.blocks(level, label["finding_class"], label["priority"], label["proof"])


def _validate_probes(case: dict, kind: str) -> None:
    name = case["id"]
    _fields(name, case, {"id", "smoke", "skills", "probes"}, {"spec_gap"})
    _flag(f"{name}.smoke", case["smoke"])
    _flag(f"{name}.spec_gap", case.get("spec_gap", False))
    seen = set()
    for probe in case["probes"]:
        where = f"{name}.{probe.get('id')}"
        extra = {"label"} if kind == "policy" else set()
        _fields(where, probe, {"id", "scenario", "answers", "gold"} | extra)
        if probe["id"] in seen:
            raise CaseError(f"{where}: duplicate probe")
        seen.add(probe["id"])
        _no_leak(where, probe["scenario"])
        _fields(f"{where}.gold", probe["gold"], set(probe["answers"]))
        for field, options in probe["answers"].items():
            if len({o for o in options if isinstance(o, str)}) != len(options) or len(options) < 2:
                raise CaseError(f"{where}.{field}: needs at least two different string options")
            _one_of(f"{where}.{field}", probe["gold"][field], tuple(options))
        if kind == "policy":
            label = probe["label"]
            _fields(f"{where}.label", label, {"level", "finding_class", "priority", "proof"})
            _one_of(f"{where}.level", label["level"], LEVELS)
            _validate_label(where, label)
            expected = "blocks" if _label_blocks(label["level"], label) else "advisory"
            if probe["gold"] != {"outcome": expected}:
                raise CaseError(f"{where}: the label means {expected}")


def load_suite(suite: Path) -> dict:
    """Read and validate `<suite>/cases/{discovery,policy,workflow}/*.yaml`."""
    cases = {"discovery": [], "policy": [], "workflow": []}
    for kind, found in cases.items():
        for path in sorted((suite / "cases" / kind).glob("*.yaml")):
            try:
                case = parse_yaml(path.read_text())
                if not isinstance(case, dict) or case.get("id") != path.stem:
                    raise CaseError("the id must match the file name")
                if kind == "discovery":
                    _validate_discovery(case)
                    if "mutation" in case:
                        case["mutation"] = suite / "mutations" / case["mutation"]
                        if not case["mutation"].is_file():
                            raise CaseError(f"missing mutation {case['mutation'].name}")
                else:
                    _validate_probes(case, kind)
            except CaseError as error:
                raise CaseError(f"{path}: {error}") from error
            found.append(case)
    if not any(cases.values()):
        raise CaseError(f"no cases under {suite}")
    return cases


def load_suites(suites: list) -> dict:
    merged = {"discovery": [], "policy": [], "workflow": []}
    for suite in suites:
        for kind, cases in load_suite(suite).items():
            merged[kind] += cases
    ids = [case["id"] for cases in merged.values() for case in cases]
    if repeated := {name for name in ids if ids.count(name) > 1}:
        raise CaseError(f"case ids used twice: {sorted(repeated)}")
    return merged


def default_repos_root() -> Path:
    """The directory beside the main checkout, also when run from a worktree."""
    found = subprocess.run(
        ["git", "-C", str(PLUGIN_REPO), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True, text=True,
    )
    return Path(found.stdout.strip()).parents[1] if found.returncode == 0 else PLUGIN_REPO.parent


# --- Snapshots -------------------------------------------------------------


class Snapshots:
    """Read commits of a local repository without touching its files or refs.

    Objects are borrowed through an alternate, so patched trees and the index
    live only in a scratch directory. User and system Git config are ignored,
    which keeps diff hashes the same on every machine.
    """

    def __init__(self, repo: Path) -> None:
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", LC_ALL="C")
        self.repo = repo
        found = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--path-format=absolute", "--git-path", "objects"],
            env=env, capture_output=True, text=True,
        )
        if found.returncode:
            raise CaseError(f"no Git repository at {repo}")
        self._scratch = tempfile.TemporaryDirectory(prefix="snapshots-")
        gitdir = Path(self._scratch.name) / "git"
        subprocess.run(["git", "init", "--quiet", "--bare", str(gitdir)], env=env, check=True)
        (gitdir / "objects/info/alternates").write_text(found.stdout)
        self._env = {**env, "GIT_DIR": str(gitdir)}

    def __enter__(self) -> "Snapshots":
        return self

    def __exit__(self, *_: object) -> None:
        self._scratch.cleanup()

    def _git(self, *args: str) -> bytes:
        done = subprocess.run(["git", *args], env=self._env, capture_output=True)
        if done.returncode:
            raise CaseError(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
        return done.stdout

    def tree(self, commit: str, path: str = "") -> str:
        try:
            return self._git("rev-parse", "--verify", f"{commit}^{{commit}}:{path}").decode().strip()
        except CaseError:
            raise CaseError(
                f"{commit}:{path} is not in {self.repo}; try `git -C {self.repo} fetch origin {commit}`"
            ) from None

    def patched(self, tree: str, patch: Path) -> str:
        self._git("read-tree", tree)
        self._git("apply", "--cached", "--whitespace=nowarn", str(patch.resolve()))
        return self._git("write-tree").decode().strip()

    def without_harness(self, tree: str) -> str:
        self._git("read-tree", tree)
        self._git("rm", "-r", "-f", "--cached", "--quiet", "--ignore-unmatch", "--", *HARNESS_PATHS)
        return self._git("write-tree").decode().strip()

    def diff(self, base: str, head: str) -> bytes:
        return self._git(
            "diff-tree", "-r", "-p", "--full-index", "--binary", "--no-renames", "--no-color",
            "--no-ext-diff", "--no-textconv", "--diff-algorithm=myers", "--unified=3", base, head,
        )

    def export(self, tree: str, target: Path) -> None:
        """Write a tree's files only: no `.git`, history or commit messages."""
        target.mkdir(parents=True)
        self._git("read-tree", tree)
        self._git(f"--work-tree={target}", "checkout-index", "--all", f"--prefix={target}/")


def diff_of(case: dict, snapshots: Snapshots) -> tuple:
    """Return `(base tree, head tree, diff)` after checking the recorded hash."""
    base, head = snapshots.tree(case["base"]), snapshots.tree(case["head"])
    if "mutation" in case:
        head = snapshots.patched(head, case["mutation"])
    base, head = snapshots.without_harness(base), snapshots.without_harness(head)
    diff = snapshots.diff(base, head)
    actual = hashlib.sha256(diff).hexdigest()
    if actual != case["diff_sha256"]:
        raise CaseError(f"{case['id']}: diff_sha256 is {actual}, expected {case['diff_sha256']}")
    return base, head, diff


def materialize(case: dict, snapshots: Snapshots, workspace: Path) -> bytes:
    """Write `base/`, `repo/` and `change.diff`, and check the gold locations."""
    base, head, diff = diff_of(case, snapshots)
    snapshots.export(base, workspace / "base")
    snapshots.export(head, workspace / "repo")
    (workspace / "change.diff").write_bytes(diff)
    if leaked := [path for path in workspace.rglob(".git")]:
        raise CaseError(f"{case['id']}: snapshot contains {leaked[0]}")
    # Any other suite tracked in the fixture's own repository.
    if labels := next(workspace.glob("**/cases/discovery/*.yaml"), None):
        raise CaseError(f"{case['id']}: the snapshot would show {labels.name} to the model")
    for defect in case["gold"]["defects"]:
        for file in defect["files"]:
            path = workspace / "repo" / file
            words = set(re.findall(r"\w+", path.read_text())) if path.is_file() else set()
            if absent := set(defect["symbols"]) - words:
                raise CaseError(f"{case['id']}.{defect['id']}: {file} lacks {sorted(absent)}")
    return diff


def export_skill(commit: str, target: Path) -> str:
    """Write the plugin's files at a commit and return the plugin version."""
    with Snapshots(PLUGIN_REPO) as snapshots:
        snapshots.export(snapshots.tree(commit, PLUGIN_PATH), target)
    manifest = (target / ".claude-plugin/plugin.json").read_text()
    return json.loads(manifest)["version"]


def resolve_ref(ref: str) -> str:
    """Resolve a Git ref, or a released plugin version such as `0.21.0`."""
    git = ["git", "-C", str(PLUGIN_REPO)]
    if re.fullmatch(r"\d+\.\d+\.\d+", ref):
        manifest = f"{PLUGIN_PATH}/.claude-plugin/plugin.json"
        log = subprocess.run(
            [*git, "log", "--format=%H", "HEAD", "--", manifest], capture_output=True, text=True
        ).stdout.split()
        for commit in log:
            shown = subprocess.run(
                [*git, "show", f"{commit}:{manifest}"], capture_output=True, text=True
            )
            if shown.returncode == 0 and json.loads(shown.stdout)["version"] == ref:
                return commit
        raise CaseError(f"no commit on HEAD releases plugin version {ref}")
    found = subprocess.run(
        [*git, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], capture_output=True, text=True
    )
    if found.returncode:
        raise CaseError(f"unknown skill ref {ref}")
    return found.stdout.strip()
