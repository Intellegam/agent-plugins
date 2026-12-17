import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ReleaseTests(unittest.TestCase):
    def test_shipped_skill_needs_a_new_version(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as work:
            for directory in (".claude-plugin", ".agents", "plugins"):
                shutil.copytree(root / directory, Path(work) / directory,
                                ignore=shutil.ignore_patterns("node_modules", ".preview-*"))

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=work, text=True).strip()

            git("init", "--quiet")
            git("add", ".")
            base = git("write-tree")
            skill = Path(work) / "plugins/dev-workflow/skills/dev-check/SKILL.md"
            skill.write_text(skill.read_text() + "\nNew instruction.\n")
            result = subprocess.run(
                [sys.executable, root / "scripts/check_plugins.py", base],
                cwd=work, text=True, capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("plugins/dev-workflow: bump the plugin version", result.stderr)
