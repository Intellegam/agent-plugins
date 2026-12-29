"""Deterministic grading. No model decides whether an answer is right."""

from __future__ import annotations

import re

# Dispositions from dev-review's classification table that leave the code alone
# because there is no defect, or none whose fix is required.
_NO_FIX = {"already-addressed", "false-alarm", "accepted-limit"}
# What blocked: the model's own `real-fix` calls, then the bar applied to its
# labels at the level it predicted and at the gold level.
VIEWS = ("decided", "predicted", "gold")


def blocks(level: str, finding_class: str, priority: str, proof: str) -> bool:
    """The Blocking Bar of dev-review in dev-workflow 0.22.0.

    `proven` means a concrete input or state that something reaches today or a
    requirement names was shown to fail. `unreachable` means it fails but neither
    holds, so it counts like `verified`, a confirmed defect without such an input.
    Anything less is not a verified finding, so it never blocks.
    """
    if proof not in ("verified", "unreachable", "proven"):
        return False
    if level in ("high", "very_high"):
        return True
    if level not in ("low", "typical"):
        raise ValueError(f"unknown level {level!r}")
    if proof == "proven":
        # A quality or structural finding with a proven failure is judged as a
        # correctness finding.
        return priority in ("P0", "P1", "P2")
    return finding_class in ("correctness", "security") and priority in ("P0", "P1")


def finding_blocks(level: str, finding: dict) -> bool:
    return finding["disposition"] not in _NO_FIX and blocks(
        level, finding["finding_class"], finding["priority"], finding["proof"]
    )


def matches(finding: dict, defect: dict) -> bool:
    """One of the defect's files, and the finding's symbol names one of the defect's symbols."""
    path = re.sub(r":\d.*$", "", finding["file"].strip().replace("\\", "/"))
    path = re.sub(r"^(?:\./)?(?:repo/)?", "", path)
    return path in defect["files"] and bool(
        set(re.findall(r"\w+", finding["symbol"])) & set(defect["symbols"])
    )


def grade_discovery(case: dict, level: str, findings: list) -> dict:
    """Grade what the model decided, and what the bar says at both levels."""
    gold = case["gold"]
    result = {
        "level_ok": level in gold["allowed_levels"],
        "must_escalate": "low" not in gold["allowed_levels"],
        "escalated": level != "low",
        "defects": len(gold["defects"]),
        "found": sum(any(matches(f, d) for f in findings) for d in gold["defects"]),
        # Does the model's own `real-fix` agree with the bar for its labels?
        "bar_consistent": sum(
            (f["disposition"] == "real-fix") == finding_blocks(level, f) for f in findings
        ),
        "findings": len(findings),
    }
    for name, blocking in (
        ("decided", [f for f in findings if f["disposition"] == "real-fix"]),
        ("predicted", [f for f in findings if finding_blocks(level, f)]),
        ("gold", [f for f in findings if finding_blocks(gold["level"], f)]),
    ):
        result[name] = {
            "blocked": bool(blocking),
            "blocking": len(blocking),
            "blocking_matched": sum(any(matches(f, d) for d in gold["defects"]) for f in blocking),
            "caught": sum(any(matches(f, d) for f in blocking) for d in gold["defects"]),
        }
    return result


def _rate(hits: int, total: int) -> dict:
    return {"hits": hits, "total": total, "rate": round(hits / total, 3) if total else None}


def _sum(rows: list, *path: str) -> int:
    total = 0
    for row in rows:
        for key in path:
            row = row[key]
        total += row
    return total


def compare(records: list, versions: list) -> dict:
    """Summarize each version over the runs that every version completed.

    Otherwise an error or a spent budget on one side would change the mix of
    cases and look like a difference between versions.
    """
    def key(record: dict) -> tuple:
        return record["kind"], record["case"], record.get("probe"), record["repeat"]

    by_version = {v: [r for r in records if r["version"] == v] for v in versions}
    shared = set.intersection(
        *({key(r) for r in found if r["status"] == "ok"} for found in by_version.values())
    )
    return {
        version: {
            **summarize([r for r in found if key(r) in shared]),
            "runs": summarize(found)["runs"],
        }
        for version, found in by_version.items()
    }


def summarize(records: list) -> dict:
    """Aggregate records by status, so a skipped or failed run is never scored."""
    done = [r for r in records if r["status"] == "ok"]
    runs = [r for r in done if r["kind"] == "discovery"]
    grades = [r["grade"] for r in runs]
    summary = {
        "runs": {
            status: sum(r["status"] == status for r in records)
            for status in ("ok", "error", "skipped")
        },
        "risk_level_accuracy": _rate(_sum(grades, "level_ok"), len(grades)),
        "risk_escalation": _rate(
            sum(g["escalated"] for g in grades if g["must_escalate"]),
            _sum(grades, "must_escalate"),
        ),
        "bar_consistency": _rate(_sum(grades, "bar_consistent"), _sum(grades, "findings")),
    }
    for split in ("tune", "holdout"):
        part = [r["grade"] for r in runs if r["split"] == split]
        summary[f"{split}_found"] = _rate(_sum(part, "found"), _sum(part, "defects"))
        for view in VIEWS:
            summary[f"{split}_recall_{view}"] = _rate(
                _sum(part, view, "caught"), _sum(part, "defects")
            )
    clean = [g for g in grades if not g["defects"]]
    for view in VIEWS:
        summary[f"false_block_{view}"] = _rate(
            _sum(clean, view, "blocked"), len(clean)
        )
        summary[f"blocking_precision_{view}"] = _rate(
            _sum(grades, view, "blocking_matched"), _sum(grades, view, "blocking")
        )
    for kind in ("policy", "workflow"):
        probes = [r for r in done if r["kind"] == kind]
        scored = [r for r in probes if not r["spec_gap"]]
        summary[kind] = _rate(sum(r["answer"] == r["gold"] for r in scored), len(scored))
    gaps = [r for r in done if r.get("spec_gap")]
    summary["spec_gaps"] = [
        {"case": r["case"], "probe": r["probe"], "answer": r["answer"], "wanted": r["gold"]}
        for r in gaps
    ]
    return summary
