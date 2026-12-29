import json
import os
import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
DEV_WORKFLOW = ROOT / "plugins" / "dev-workflow"
REVIEWER_LAUNCH = re.compile(
    r"spawn_agent|\b(?:launch|spawn|us|delegat)(?:e?s|e?d|e|ing)?\b"
    r"[^.]*?\b(?:reviewers?|review\s+sub-agents?|read-only\s+review)\b"
    r"|\bfresh\b[^.]*?\breview",
    re.I,
)


class SubAgentModelPolicyTests(unittest.TestCase):
    def test_policy_is_canonical_and_injected(self):
        policy_path = DEV_WORKFLOW / "references" / "sub-agent-model-policy.md"
        policy = policy_path.read_text()
        self.assertTrue(policy.strip())

        hook_path = DEV_WORKFLOW / "hooks" / "inject-workflow.sh"
        injected = subprocess.run(
            [str(hook_path)], input="", text=True, capture_output=True, check=True
        ).stdout
        self.assertIn(policy, injected)

        launching = {
            path.parent.name
            for path in DEV_WORKFLOW.glob("skills/*/SKILL.md")
            if REVIEWER_LAUNCH.search(path.read_text())
        }
        self.assertLessEqual({"babysit-pr", "dev-review", "dev-sync", "merge-risk", "promote"}, launching)
        # setup launches nothing but picks the model of generated reviewer wrappers.
        for skill in sorted(launching | {"setup"}):
            with self.subTest(skill=skill):
                skill_path = DEV_WORKFLOW / "skills" / skill / "SKILL.md"
                content = skill_path.read_text()
                reference = "../../references/sub-agent-model-policy.md"
                self.assertIn(reference, content)

    def test_coder_can_resolve_the_shared_implementation_rules(self):
        reference = "references/implementation-bar.md"
        self.assertTrue((DEV_WORKFLOW / reference).read_text().strip())
        for path in ("agents/dev-coder.md", "hooks/dev-workflow.md"):
            self.assertIn(f"`${{CLAUDE_PLUGIN_ROOT}}/{reference}`", (DEV_WORKFLOW / path).read_text())

        link = "../../../" + reference
        for name in ("quality-reviewer.md", "structural-lean-reviewer.md"):
            reviewer = DEV_WORKFLOW / "skills/dev-review/references" / name
            self.assertIn(f"`{link}`", reviewer.read_text())

    def test_reviewers_can_resolve_the_comparison_bar(self):
        references = DEV_WORKFLOW / "skills/dev-review/references"
        self.assertTrue((references / "comparison-bar.md").read_text().strip())
        for name in ("quality-reviewer.md", "correctness-reviewer.md"):
            with self.subTest(reviewer=name):
                self.assertIn("`comparison-bar.md`", (references / name).read_text())

    def test_reviewers_cap_p3_findings(self):
        for name in ("correctness", "quality", "structural-lean"):
            with self.subTest(reviewer=name):
                contract = DEV_WORKFLOW / f"skills/dev-review/references/{name}-reviewer.md"
                self.assertIn("Report at most five P3 findings.", contract.read_text())

    def test_subagent_hook_skips_reviewers_and_coders(self):
        hooks = json.loads((DEV_WORKFLOW / "hooks" / "hooks.json").read_text())["hooks"]
        matchers = [entry["matcher"] for entry in hooks["SubagentStart"]]

        def matches(agent):
            return any(re.search(matcher, agent) for matcher in matchers)

        for agent in ("general-purpose", "claude"):
            self.assertTrue(matches(agent), agent)
        packaged = {path.stem for path in DEV_WORKFLOW.glob("agents/*.md")}
        self.assertLessEqual({"dev-coder", "dev-quality-reviewer"}, packaged)
        for agent in packaged | {f"dev-workflow:{name}" for name in packaged} | {"", "Explore", "claude-code-guide", "my-claude"}:
            self.assertFalse(matches(agent), agent)

    def test_session_hook_covers_every_session_source(self):
        hooks = json.loads((DEV_WORKFLOW / "hooks" / "hooks.json").read_text())["hooks"]
        for source in ("startup", "resume", "clear", "compact"):
            with self.subTest(source=source):
                commands = [
                    hook["command"]
                    for entry in hooks["SessionStart"]
                    # Hosts treat a missing, empty or "*" matcher as every source.
                    if entry.get("matcher", "") in ("", "*") or re.fullmatch(entry["matcher"], source)
                    for hook in entry["hooks"]
                ]
                self.assertTrue(any("inject-workflow.sh" in command for command in commands))

    def test_retired_terms_stay_out_of_plugin_prose(self):
        for path in DEV_WORKFLOW.rglob("*.md"):
            with self.subTest(path=str(path.relative_to(ROOT))):
                # #65 replaced "material contract" with the implementation bar's "material failure".
                self.assertNotRegex(path.read_text(), r"(?i)material[\s-]+contract")

    def test_catalog_descriptions_fit_session_budget(self):
        for path in [*DEV_WORKFLOW.glob("agents/*.md"), *DEV_WORKFLOW.glob("skills/*/SKILL.md")]:
            with self.subTest(path=path):
                header = path.read_text().split("---", 2)[1]
                self.assertRegex(header, r"(?m)^description: [^\n]{1,200}$(?!\n[ \t])")

    def test_configured_hooks_return_plain_session_and_json_subagent_context(self):
        hooks = json.loads((DEV_WORKFLOW / "hooks" / "hooks.json").read_text())["hooks"]
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(DEV_WORKFLOW)}

        def run(event):
            command = hooks[event][0]["hooks"][0]["command"]
            return subprocess.run(
                command, shell=True, input="", env=env, text=True, capture_output=True, check=True
            ).stdout

        plain = run("SessionStart")
        self.assertIn("<dev-workflow>", plain)
        self.assertIn(f"`{DEV_WORKFLOW}/references/implementation-bar.md`", plain)
        self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", plain)
        self.assertEqual(
            json.loads(run("SubagentStart")),
            {
                "hookSpecificOutput": {
                    "hookEventName": "SubagentStart",
                    "additionalContext": plain,
                }
            },
        )

    def test_packaged_claude_agents_use_an_explicit_permitted_model(self):
        agent_paths = sorted(ROOT.glob("plugins/*/agents/*.md"))
        self.assertLessEqual({"dev-coder", "dev-quality-reviewer"}, {path.stem for path in agent_paths})

        for path in agent_paths:
            with self.subTest(path=path.name):
                frontmatter = path.read_text().split("---", 2)[1]
                match = re.search(r"^model:[ \t]*(\S.*?)\s*$", frontmatter, re.M)
                self.assertIsNotNone(match)
                model = match.group(1).strip("'\"").lower()
                self.assertNotEqual(model, "inherit")
                if path.stem.endswith("reviewer"):
                    self.assertFalse(any(name in model for name in ("astra", "fable")))


if __name__ == "__main__":
    unittest.main()
