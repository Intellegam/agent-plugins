import json
import re
import subprocess
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def version(value):
    require(re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", value, re.ASCII),
            f"Expected MAJOR.MINOR.PATCH, got {value!r}")
    return tuple(map(int, value.split(".")))


def check(base):
    versions = {}
    for host, catalog in (("claude", ".claude-plugin"), ("codex", ".agents/plugins")):
        market = json.loads((Path(catalog) / "marketplace.json").read_text())
        require(market.get("name") == "intellegam-agent-plugins", f"{host}: wrong marketplace name")
        if host == "claude":
            owner = market.get("owner", {}).get("name")
            require(isinstance(owner, str) and owner, "Claude marketplace needs an owner")
        entries = market["plugins"]
        manifests = {p.parents[1].name: p for p in Path("plugins").glob(f"*/.{host}-plugin/plugin.json")}
        require(manifests and sorted(manifests) == sorted(e["name"] for e in entries),
                f"{host}: register each plugin exactly once")
        for entry in entries:
            name = entry["name"]
            path = manifests[name]
            manifest = json.loads(path.read_text())
            require(manifest["name"] == name, f"{path}: wrong plugin name")
            release = manifest["version"]
            require(versions.setdefault(name, release) == release, f"{name}: hosts disagree on version")
            source = f"./plugins/{name}"
            if host == "claude":
                require(entry["version"] == release, f"{name}: stale Claude marketplace version")
            else:
                require(isinstance(entry.get("policy", {}), dict), f"{name}: invalid Codex policy")
                source = {"source": "local", "path": source}
                require("version" not in entry, f"{name}: Codex catalog is unversioned")
            require(entry["source"] == source, f"{name}: wrong {host} source")
            current = version(release)
            if base:
                check_bump(base, path, current)

    for name, server, launcher in (
        ("codex", "codex-agent", ["bunx"]),
        ("claude-code", "claude-agent", ["npx", "-y"]),
    ):
        path = Path("plugins") / name / ".mcp.json"
        servers = json.loads(path.read_text())["mcpServers"]
        command = servers[server]
        argv = [command["command"], *command["args"]]
        require(argv[:-1] == launcher, f"{path}: expected launcher {launcher}")
        pin = argv[-1]
        prefix = f"github:Intellegam/{name}-mcp#v"
        require(pin.startswith(prefix), f"{path}: expected {prefix}<version>")
        version(pin[len(prefix):])


def check_bump(base, path, current):
    def git(*args):
        return subprocess.check_output(["git", *args], text=True)

    if not git("ls-tree", base, "--", str(path)):
        return
    old = version(json.loads(git("show", f"{base}:{path}"))["version"])
    root = path.parents[1]
    changed = git("diff", "--name-only", base, "--", str(root),
                  f":(exclude){root}/tests/**", f":(exclude){root}/README.md")
    require(not changed or current > old, f"{root}: bump the plugin version for shipped changes")


if __name__ == "__main__":
    check(sys.argv[1] if len(sys.argv) > 1 else None)
