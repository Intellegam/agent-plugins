"""Check a PR's card and ask for a reason when a fix or refactor adds test lines.

Reads PR_TITLE, PR_BODY, PR_BASE, PR_HEAD and the owner:branch labels
PR_BASE_LABEL and PR_HEAD_LABEL. Card errors fail the run; a missing test reason
only warns. Branch promotions carry no card and are skipped.
"""

import html
import os
import re
import subprocess
import sys
from pathlib import Path

SPEC = Path(__file__).resolve().parents[2] / "plugins/dev-workflow/references/pr-card.md"
UNRATED = "Not rated"
LEVELS = ("●○○○ Low risk", "●●○○ Typical risk", "●●●○ High risk", "●●●● Very high risk")
PRIORITIES = ("‼ Urgent priority", "▮▮▮ High priority", "▮▮▯ Medium priority", "▮▯▯ Low priority")
# Long-lived branches in promotion order, as the promote skill names them.
STAGES = ("dev", "staging", "main", "production")
SECTIONS = ("#### Merge risk", "#### Size", "## Design changes")
RATED_SECTIONS = ("#### Touches", "<sub>Overview as of <code>", "<!-- linear:extension")

REGION = re.compile(
    r"^<!-- pr-card:start head=[0-9a-f]{40} base=[0-9a-f]{40} target=\S+ -->\n(.*?)^<!-- pr-card:end -->",
    re.S | re.M,
)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1", re.S | re.M)
CODE = re.compile(FENCE.pattern + r"|`[^`\n]+`", FENCE.flags)
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|fixtures)/|(^|/)test_[^/]*$|\.(test|spec)\.[^/]+$")
REASON = re.compile(r"^[^\w\n]*material failures?[^\w\n]+\w", re.I | re.M)


def is_promotion(base, head):
    # Titles are free text, so only the branches decide. The owner rules out a fork's own dev or main.
    base_owner, _, base_branch = base.partition(":")
    head_owner, _, head_branch = head.partition(":")
    return base_owner == head_owner and head_branch in STAGES and base_branch in STAGES[STAGES.index(head_branch) + 1 :]


def card_errors(body):
    spec = " ".join(SPEC.read_text(encoding="utf-8").split())
    for text in (UNRATED, *LEVELS, *PRIORITIES, *SECTIONS, *RATED_SECTIONS):
        if text not in spec:
            yield f"pr-card.md no longer contains '{text}'; update check_pr_body.py to match"

    region = REGION.search(body)
    if not region:
        yield "the body has no PR card between pr-card:start (full head and base SHAs, target) and pr-card:end"
        return
    if body[:region.start()].strip():
        yield "the PR card must be at the very top of the body"
    if len(re.findall("<!-- pr-card:(?:start|end)", CODE.sub("", body))) != 2:
        yield "the body has more than one PR card region"
    card = region[1].strip()
    if "<kbd>" in CODE.sub("", card):
        yield "pills are code spans, not <kbd>"

    header = card.split("\n", 1)[0].strip()
    levels, priorities = "|".join((UNRATED, *LEVELS)), "|".join(PRIORITIES)
    if not re.fullmatch(f"`({levels})`( · `({priorities})`)?", header):
        yield "the card must open with a risk pill such as `●●○○ Typical risk`, then optionally a priority pill"
    if not 2 <= len(re.findall(r"^`[^`\n]+` *&nbsp;", card, re.M)) <= 4:
        yield "the summary needs two to four lines that start with a pill label, such as `Why` &nbsp;"
    for section in SECTIONS + (() if header.startswith(f"`{UNRATED}`") else RATED_SECTIONS):
        if not re.search(f"^{re.escape(section)}", card, re.M):
            yield f"the card has no '{section}'"


def net_test_lines(base, head):
    # Without rename detection a moved test file still nets to zero.
    diff = subprocess.check_output(
        ["git", "diff", "--numstat", "--no-renames", "-z", f"{base}...{head}"], text=True
    )
    rows = (row.split("\t") for row in diff.split("\0") if row)
    return sum(int(a) - int(d) for a, d, path in rows if a != "-" and TEST_PATH.search(path))


def main():
    if is_promotion(os.environ["PR_BASE_LABEL"], os.environ["PR_HEAD_LABEL"]):
        print("Branch promotion: no PR card expected.")
        return

    title = os.environ["PR_TITLE"]
    body = os.environ["PR_BODY"].replace("\r\n", "\n")

    if re.match(r"(fix|refactor)(\([^)]*\))?!?:", title, re.I):
        added = net_test_lines(os.environ["PR_BASE"], os.environ["PR_HEAD"])
        if added > 0 and not REASON.search(html.unescape(FENCE.sub("", body))):
            print(
                f"::warning title=Test lines::This fix or refactor adds {added} net test lines. Remove them, or add a "
                "line to the PR body: 'Material failure: <what breaks unnoticed without the test>'."
            )

    errors = list(card_errors(body))
    for error in errors:
        print(f"::error title=PR card::{error}. See plugins/dev-workflow/references/pr-card.md")
    sys.exit(bool(errors))


if __name__ == "__main__":
    main()
