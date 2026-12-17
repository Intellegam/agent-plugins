import json
import os
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path, revision=None):
    if revision:
        return json.loads(subprocess.check_output(
            ["git", "show", f"{revision}:{path.relative_to(ROOT)}"], cwd=ROOT
        ))
    return json.loads(path.read_text())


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
            entries = read(ROOT / catalog)["plugins"]
            self.assertCountEqual([entry["name"] for entry in entries], list(manifests))
            for entry in entries:
                name = entry["name"]
                with self.subTest(host=host, plugin=name):
                    manifest = manifests[name]
                    self.assertEqual(manifest["name"], name)
                    version = manifest["version"]
                    self.assertRegex(version, r"^\d+\.\d+\.\d+$")
                    self.assertEqual(version, versions.setdefault(name, version))
                    path = f"./plugins/{name}"
                    if host == "claude":
                        self.assertEqual(entry["source"], path)
                        self.assertEqual(entry["version"], version)
                    else:
                        self.assertEqual(entry["source"], {"source": "local", "path": path})
                        self.assertNotIn("version", entry)

    def test_mcp_servers_are_pinned(self):
        for plugin, server in (("codex", "codex-agent"), ("claude-code", "claude-agent")):
            config = read(ROOT / "plugins" / plugin / ".mcp.json")
            args = config["mcpServers"][server]["args"]
            package = next(arg for arg in args if not arg.startswith("-"))
            self.assertRegex(package, rf"^github:Intellegam/{plugin}-mcp#v\d+\.\d+\.\d+$")

    def test_shipped_changes_refresh_plugin_cache(self):
        base = os.environ.get("PLUGIN_BASE")
        if not base:
            self.skipTest("Set PLUGIN_BASE to the base commit for release checks")

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=ROOT, text=True).splitlines()

        previous = git("ls-tree", "-r", "--name-only", base, "--", "plugins")
        changes = git("diff", "--no-renames", "--name-only", base, "--", "plugins")
        shipped = {
            "agents", "assets", "hooks", "skills", "references", "tools", ".mcp.json",
            ".claude-plugin", ".codex-plugin",
        }
        changed_plugins = {
            path.parts[1] for path in map(Path, changes)
            if len(path.parts) >= 3 and path.parts[2] in shipped and "tests" not in path.parts[3:]
        }
        for manifest in ROOT.glob("plugins/*/.*-plugin/plugin.json"):
            plugin = manifest.parents[1].name
            if plugin in changed_plugins and str(manifest.relative_to(ROOT)) in previous:
                with self.subTest(plugin=plugin, host=manifest.parent.name):
                    old = read(manifest, base)["version"]
                    new = read(manifest)["version"]
                    self.assertGreater(
                        tuple(map(int, new.split("."))), tuple(map(int, old.split("."))),
                        f"Bump {plugin} to refresh cached installations",
                    )
