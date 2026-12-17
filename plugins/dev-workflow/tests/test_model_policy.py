import json
import os
import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
DEV_WORKFLOW = ROOT / "plugins" / "dev-workflow"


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

        for relative in (
            "skills/dev-review/SKILL.md",
            "skills/dev-sync/SKILL.md",
            "skills/merge-risk/SKILL.md",
            "skills/promote/SKILL.md",
            "skills/setup/SKILL.md",
        ):
            with self.subTest(path=relative):
                skill_path = DEV_WORKFLOW / relative
                content = skill_path.read_text()
                reference = "../../references/sub-agent-model-policy.md"
                self.assertIn(reference, content)
                self.assertEqual((skill_path.parent / reference).resolve(), policy_path)

    def test_coder_can_resolve_the_shared_implementation_rules(self):
        coder = (DEV_WORKFLOW / "agents/dev-coder.md").read_text()
        reference = re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^`]+)", coder)
        self.assertIsNotNone(reference)
        workflow = (DEV_WORKFLOW / reference.group(1)).read_text()
        start, stop = re.findall(r"`(#+ [^`]+)`", coder)
        self.assertEqual((start, stop), ("### 2. Implement", "#### Delegation"))
        lines = workflow.splitlines()
        self.assertLess(lines.index(start), lines.index(stop))

    def test_configured_hooks_return_plain_session_and_json_subagent_context(self):
        hooks = json.loads((DEV_WORKFLOW / "hooks" / "hooks.json").read_text())["hooks"]
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(DEV_WORKFLOW)}
        self.assertIsNotNone(re.fullmatch(hooks["SubagentStart"][0]["matcher"], "general-purpose"))

        def run(event):
            command = hooks[event][0]["hooks"][0]["command"]
            return subprocess.run(
                command, shell=True, input="", env=env, text=True, capture_output=True, check=True
            ).stdout

        plain = run("SessionStart")
        self.assertIn("<dev-workflow>", plain)
        self.assertEqual(
            json.loads(run("SubagentStart")),
            {
                "hookSpecificOutput": {
                    "hookEventName": "SubagentStart",
                    "additionalContext": plain,
                }
            },
        )

    def test_packaged_claude_reviewers_use_an_explicit_permitted_model(self):
        reviewer_paths = sorted((DEV_WORKFLOW / "agents").glob("*reviewer.md"))
        self.assertTrue(reviewer_paths)

        for path in reviewer_paths:
            with self.subTest(path=path.name):
                frontmatter = path.read_text().split("---", 2)[1]
                match = re.search(r"^model:\s*(.+?)\s*$", frontmatter, re.M)
                self.assertIsNotNone(match)
                model = match.group(1).strip("'\"").lower()
                self.assertNotEqual(model, "inherit")
                self.assertFalse(any(name in model for name in ("astra", "fable")))


if __name__ == "__main__":
    unittest.main()
