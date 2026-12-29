import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"

ROOTED_REFERENCE = re.compile(r'(\$\{CLAUDE_PLUGIN_ROOT\}|<skill-base>)[\\"]*/([\w./-]*[\w-])')
RELATIVE_REFERENCE = re.compile(
    r"`((?:\.\./)+[\w./-]+|[\w-][\w./-]*/[\w./-]+\.\w+|[\w-]+\.md)`"  # code span
    r"|\]\((?!\w+:)([\w.][^)#\s]*)"  # Markdown link
)
# Files of the repository a plugin runs in, and example paths.
NOT_PLUGIN_FILES = {"AGENTS.md", "CLAUDE.md", "README.md", "SKILL.md", "src/config.py", "src/config.js"}


def read(path):
    return json.loads(path.read_text())


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True)


class PluginContracts(unittest.TestCase):
    def test_marketplaces_match_installed_manifests(self):
        versions = {}
        for host, catalog in (
            ("claude", ".claude-plugin/marketplace.json"),
            ("codex", ".agents/plugins/marketplace.json"),
        ):
            manifests = {
                path.parents[1].name: read(path)
                for path in ROOT.glob(f"plugins/*/.{host}-plugin/plugin.json")
            }
            market = read(ROOT / catalog)
            self.assertEqual(market["name"], "intellegam-agent-plugins")
            if host == "claude":
                self.assertIsInstance(market["owner"]["name"], str)
                self.assertTrue(market["owner"]["name"].strip())
            self.assertTrue(manifests, host)
            entries = market["plugins"]
            self.assertCountEqual([entry["name"] for entry in entries], list(manifests))
            for entry in entries:
                name = entry["name"]
                with self.subTest(host=host, plugin=name):
                    manifest = manifests[name]
                    self.assertEqual(manifest["name"], name)
                    version = manifest["version"]
                    self.assertRegex(version, rf"^{VERSION}\Z")
                    self.assertEqual(version, versions.setdefault(name, version))
                    path = f"./plugins/{name}"
                    if host == "claude":
                        self.assertEqual(entry["source"], path)
                        self.assertEqual(entry["version"], version)
                    else:
                        self.assertIsInstance(entry.get("policy", {}), dict)
                        self.assertEqual(entry["source"], {"source": "local", "path": path})
                        self.assertNotIn("version", entry)

    def test_mcp_servers_are_pinned(self):
        for plugin, server, launcher in (
            ("codex", "codex-agent", ["bunx"]),
            ("claude-code", "claude-agent", ["npx", "-y"]),
        ):
            config = read(ROOT / "plugins" / plugin / ".mcp.json")
            command = config["mcpServers"][server]
            *prefix, package = [command["command"], *command["args"]]
            self.assertEqual(prefix, launcher)
            self.assertRegex(package, rf"^github:Intellegam/{plugin}-mcp#v{VERSION}\Z")

    def test_plugin_file_references_resolve(self):
        checked = 0
        for path in [*ROOT.glob("plugins/**/*.md"), *ROOT.glob("plugins/*/hooks/hooks.json")]:
            if "node_modules" in path.parts:
                continue
            parts = path.relative_to(ROOT).parts
            plugin = ROOT.joinpath(*parts[:2])
            roots = {"${CLAUDE_PLUGIN_ROOT}": plugin, "<skill-base>": ROOT.joinpath(*parts[:4])}
            text = path.read_text()
            references = [(ref, [roots[root]]) for root, ref in ROOTED_REFERENCE.findall(text)]
            for match in RELATIVE_REFERENCE.finditer(text):
                ref = match[1] or match[2]
                if ref not in NOT_PLUGIN_FILES:
                    # A skill may name a file in its own references/ without the folder.
                    folders = [path.parent] if "/" in ref else [path.parent, path.parent / "references"]
                    # Hosts inject agent and hook text without its location, so only rooted paths work there.
                    references.append((ref, [] if parts[2] in {"agents", "hooks"} else folders))
            for ref, folders in references:
                checked += 1
                with self.subTest(file=str(path.relative_to(ROOT)), reference=ref):
                    targets = [(folder / ref).resolve() for folder in folders]
                    # Plugins are installed on their own, so a target outside the plugin is missing too.
                    self.assertTrue(
                        any(target.exists() and plugin in target.parents for target in targets),
                        "Reference does not resolve inside its plugin",
                    )
        self.assertGreater(checked, 0)

    def test_code_has_no_banner_or_unused_suppression_comments(self):
        weeds = r"(#|//|/\*)[[:space:]]*[-=*]{3,}|#[[:space:]]*noqa"
        found = subprocess.run(
            ["git", "grep", "-nE", weeds, "--", ".", ":!*.md"], cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(found.returncode, 1, found.stdout + found.stderr)

    def test_shipped_changes_refresh_plugin_cache(self):
        base = os.environ.get("PLUGIN_BASE")
        if not base:
            self.skipTest("Set PLUGIN_BASE to the base commit for release checks")

        self.assert_shipped_versions(ROOT, base)

    def assert_shipped_versions(self, root, base):
        previous = git(root, "ls-tree", "-r", "--name-only", "-z", base, "--", "plugins").split("\0")
        changes = git(root, "diff", "--no-renames", "--name-only", "-z", base, "--", "plugins").split("\0")
        changed_plugins = {
            path.parts[1] for path in map(Path, changes)
            if len(path.parts) >= 3 and path.parts[2] not in {"README.md", "tests"}
        }
        for manifest in root.glob("plugins/*/.*-plugin/plugin.json"):
            plugin = manifest.parents[1].name
            if plugin in changed_plugins and str(manifest.relative_to(root)) in previous:
                old = json.loads(git(root, "show", f"{base}:{manifest.relative_to(root)}"))["version"]
                self.assertRegex(old, rf"^{VERSION}\Z")
                new = read(manifest)["version"]
                self.assertGreater(
                    tuple(map(int, new.split("."))), tuple(map(int, old.split("."))),
                    f"Bump {plugin} to refresh cached installations",
                )

    def test_unversioned_skill_edit_fails_the_release_check(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            plugin = Path("plugins/dev-workflow")
            for path in (plugin / ".claude-plugin/plugin.json", plugin / "skills/dev-check/SKILL.md"):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, root / path)

            git(root, "init", "--quiet")
            git(root, "add", ".")
            base = git(root, "write-tree").strip()
            (root / plugin / "skills/dev-check/SKILL.md").write_text("Changed skill")
            with self.assertRaisesRegex(AssertionError, "Bump dev-workflow"):
                self.assert_shipped_versions(root, base)
