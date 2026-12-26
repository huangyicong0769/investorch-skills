"""Exercise a verified Codex release in a disposable local profile without logging in."""

import argparse
import asyncio
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

if __package__:
    from . import codex_package as codex
    from .package import ROOT, SKILL_NAMES, check, digest, inventory, verified_bytes
else:
    import codex_package as codex
    from package import ROOT, SKILL_NAMES, check, digest, inventory, verified_bytes


def tree(root: Path, *, exclude_top: str | None = None) -> dict[str, bytes]:
    files = {}
    for path in root.rglob("*"):
        if path.relative_to(root).parts[0] == exclude_top:
            continue
        check(not path.is_symlink(), "Unexpected link in installed resources")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path.read_bytes()
    return files


async def discover(
    binary: Path, cwd: Path, env: dict[str, str], *, wait_for_version: str | None = None
) -> tuple[list, list]:
    """Start a new stdio server for each observation. Ignore unrelated notifications."""
    process = await asyncio.create_subprocess_exec(
        binary,
        "app-server",
        cwd=cwd,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        limit=4 * 1024 * 1024,
    )

    async def request(sequence, method, params):
        packet = {"method": method, "params": params}
        if sequence is not None:
            packet["id"] = sequence
        process.stdin.write((json.dumps(packet) + "\n").encode())
        await process.stdin.drain()
        if sequence is None:
            return
        while line := await process.stdout.readline():
            reply = json.loads(line)
            if reply.get("id") == sequence:
                check("result" in reply, f"App Server rejected {method}")
                return reply["result"]
        raise ValueError(f"App Server stopped during {method}")

    try:
        async with asyncio.timeout(40):
            await request(1, "initialize", {"clientInfo": {"name": "investorch_check", "version": "1.0.0"}})
            await request(None, "initialized", {})
            # Git refresh runs asynchronously at startup. Observe it before reloading the Skills.
            sequence = 2
            while True:
                listings = await request(sequence, "plugin/list", {"cwds": [str(cwd)]})
                check(not listings["marketplaceLoadErrors"], "Marketplace discovery failed")
                sequence += 1
                if wait_for_version is None or any(
                    row["id"] == codex.SELECTOR and row.get("localVersion") == wait_for_version
                    for market in listings["marketplaces"]
                    for row in market["plugins"]
                ):
                    break
                await asyncio.sleep(0.2)
            skills = await request(sequence, "skills/list", {"cwds": [str(cwd)], "forceReload": True})
            (group,) = skills["data"]
            check(group["cwd"] == str(cwd) and not group["errors"], "Skill discovery failed")
            return group["skills"], listings["marketplaces"]
    finally:
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=5)
        except TimeoutError:
            process.kill()
            await process.wait()


def installed_root(skills: list, profile: Path, installed: bool) -> Path | None:
    name_prefix = codex.PLUGIN + ":"
    entries = [s for s in skills if s.get("pluginId") == codex.SELECTOR or s["name"].startswith(name_prefix)]
    if not installed:
        check(not entries, "Removed plugin is still visible")
        return None
    expected = {name_prefix + name for name in SKILL_NAMES}
    check(len(entries) == len(expected) and {s["name"] for s in entries} == expected, "Missing or duplicate Skills")
    roots = set()
    for entry in entries:
        check(entry["enabled"] is True and entry["pluginId"] == codex.SELECTOR, "Disabled or unrelated Skill")
        path = Path(entry["path"]).resolve(strict=True)
        check(path.is_relative_to(profile), "Installed Skill outside disposable profile")
        name = entry["name"].removeprefix(name_prefix)
        check(path.parts[-3:] == ("skills", name, "SKILL.md"), "Unexpected Skill entry path")
        roots.add(path.parents[2])
    check(len(roots) == 1, "Mixed installation roots")
    return roots.pop()


def check_resources(root: Path, cwd: Path, env: dict[str, str]) -> dict:
    observer = root / "skills/qmt-strategy/scripts/check_observation.py"
    run = subprocess.run(
        [sys.executable, "-IB", observer], cwd=cwd, env=env, text=True, capture_output=True, check=True, timeout=30
    )
    result = json.loads(run.stdout)
    check(
        result == {"syntax": "pass", "pure_math_cases": 8, "simulated_callbacks": 5, "qmt_runtime": "not_executed"},
        "Unexpected observer result",
    )
    for window in (20, 60):
        source = root / f"skills/rqalpha-strategy/assets/momentum{window}.py"
        copy = cwd / source.name
        shutil.copyfile(source, copy)
        check(copy.read_bytes() == source.read_bytes(), "Strategy copy differs")
    return result


class LocalClient:
    def __init__(self, binary: Path, work: Path):
        self.binary = binary.absolute()
        self.work = work
        self.profile = work / "home/.codex"
        self.cwd = work / "独立工作区 CLI"
        self.source = work / "本地 Marketplace"
        for directory in (self.profile, self.cwd, work / "tmp"):
            directory.mkdir(parents=True)
        self.env = {
            "HOME": str(self.profile.parent),
            "CODEX_HOME": str(self.profile),
            "TMPDIR": str(work / "tmp"),
            "LANG": "C.UTF-8",
            "PATH": os.pathsep.join([str(self.binary.parent), os.defpath]),
        }
        self.manual = self.profile.parent / ".agents/skills/investorch/SKILL.md"
        self.manual.parent.mkdir(parents=True)
        self.manual.write_text("---\nname: investorch\ndescription: Manual fixture\n---\nLocal copy.\n")
        business = self.profile.parent / ".investorch/workspace"
        business.mkdir(parents=True)
        (business / "local.txt").write_text("User content\n")
        other = work / "other" / codex.INDEX
        other.parent.mkdir(parents=True)
        other.write_text(json.dumps({"name": "another-collection", "plugins": []}))
        self.guards = {p: tree(p) for p in [self.manual.parent, business.parent, work / "other"]}
        self.command("plugin", "marketplace", "add", str(work / "other"))

    def command(self, *args: str) -> str:
        reply = subprocess.run(
            [self.binary, *args], cwd=self.cwd, env=self.env, text=True, capture_output=True, timeout=60, check=False
        )
        check(reply.returncode == 0, f"Codex {' '.join(args[:3])} exited {reply.returncode}")
        return reply.stdout

    def install(self, source: Path) -> None:
        self.command("plugin", "marketplace", "add", str(source))
        data = json.loads(self.command("plugin", "list", "--marketplace", codex.MARKETPLACE, "--available", "--json"))
        matches = [item for item in data["installed"] + data["available"] if item["pluginId"] == codex.SELECTOR]
        check(len(matches) == 1 and Path(matches[0]["marketplaceSource"]["source"]) == source, "Wrong plugin source")
        self.command("plugin", "add", codex.SELECTOR)

    def inspect(self, files: dict[str, bytes] | None, *, wait_for_version: str | None = None) -> Path | None:
        skills, markets = asyncio.run(discover(self.binary, self.cwd, self.env, wait_for_version=wait_for_version))
        # App Server omits an empty marketplace. Inspect source registration separately.
        registered = json.loads(self.command("plugin", "marketplace", "list", "--json"))["marketplaces"]
        roots = {m["name"]: Path(m["root"]) for m in registered}
        check(roots.get("another-collection") == self.work / "other", "Other marketplace lost")
        check((codex.MARKETPLACE in roots) == (files is not None), "Unexpected source registration")
        check(any(Path(s["path"]) == self.manual and s["enabled"] for s in skills), "Manual Skill lost")
        check(all(tree(folder) == expected for folder, expected in self.guards.items()), "Unrelated content changed")
        root = installed_root(skills, self.profile, files is not None)
        listings = [row for market in markets if market["name"] == codex.MARKETPLACE for row in market["plugins"]]
        if files is None:
            check(not listings, "Removed marketplace still present")
            return None
        (plugin,) = listings
        metadata = json.loads(files["plugin.json"])
        check(plugin["id"] == codex.SELECTOR and plugin["enabled"] and plugin["installed"], "Plugin not enabled")
        check(plugin["localVersion"] == metadata["version"], "Wrong local plugin version")
        interface = metadata["extensions"]["com.openai"]["interface"]
        check(interface.items() <= plugin["interface"].items(), "Plugin presentation differs")
        check(tree(root) == files, "Installed plugin bytes differ from the archive")
        return root

    def remove(self) -> None:
        self.command("plugin", "remove", codex.SELECTOR)
        self.command("plugin", "marketplace", "remove", codex.MARKETPLACE)
        self.inspect(None)


def git_updates(client: LocalClient, expected: dict[str, bytes], candidate: dict[str, bytes]) -> None:
    """Follow two local commits with the real client's Git transport and startup refresh."""
    source = client.work / "fixture"
    shutil.copytree(client.source, source)
    url = "https://example.invalid/investorch-skills.git"
    (client.profile.parent / ".gitconfig").write_text(f'[url "{source.as_uri()}"]\n    insteadOf = {url}\n')
    client.env["GIT_CONFIG_NOSYSTEM"] = "1"
    client.env["GIT_TERMINAL_PROMPT"] = "0"

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
            cwd=source,
            env=client.env,
            check=True,
            timeout=30,
        )

    git("init", "-q", "--initial-branch=main")
    git("commit", "--allow-empty", "-qm", "test: keep the default branch free of plugins")
    git("switch", "-q", "-c", "codex-marketplace")
    git("add", "--force", ".agents", "plugins")
    git("commit", "-qm", "test: stage the verified marketplace fixture")
    client.command("plugin", "marketplace", "add", url, "--ref", "codex-marketplace")
    client.command("plugin", "add", codex.SELECTOR)
    client.inspect(expected)
    for name, content in candidate.items():
        if expected[name] != content:
            (source / codex.PREFIX / name).write_bytes(content)
    git("commit", "-qam", "test: advance the sample release and a Skill resource")
    client.inspect(candidate, wait_for_version=json.loads(candidate["plugin.json"])["version"])
    client.remove()
    check(tree(client.source / codex.PREFIX) == expected, "Original ZIP source changed")


def lifecycle(client: LocalClient, content: bytes, expected: dict[str, bytes]) -> dict:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        archive.extractall(client.source)
    client.install(client.source)
    root = client.inspect(expected)
    result = check_resources(root, client.cwd, client.env)
    check(tree(root) == expected, "Reading installed resources changed them")

    # Simulate a future patch on a separate copy. Never modify the release or the installed cache.
    patch = client.work / "next"
    shutil.copytree(client.source, patch)
    version = json.loads(expected["plugin.json"])["version"]
    series, number = version.rsplit(".", 1)
    newer = f"{series}.{int(number) + 1}"
    candidate = expected.copy()
    candidate["plugin.json"] = codex.metadata(newer)[codex.PREFIX + "/plugin.json"]
    marker = "skills/investorch/references/maintenance.md"
    candidate[marker] += b"\nFixture for the next patch.\n"
    for path in ("plugin.json", marker):
        (patch / codex.PREFIX / path).write_bytes(candidate[path])
    client.remove()
    client.install(patch)
    client.inspect(candidate)
    client.remove()
    client.install(client.source)
    client.inspect(expected)
    client.remove()
    git_updates(client, expected, candidate)
    return {
        "git_startup_update": newer,
        "version": version,
        "simulated_update": newer,
        "installed_files": len(expected),
        "observation": result,
    }


def qualify(archive: Path, binary: Path) -> dict:
    version, portable = inventory(ROOT)
    files = codex.files(version, portable)
    content = verified_bytes(archive, files)
    prefix = codex.PREFIX + "/"
    expected = {name.removeprefix(prefix): data for name, data in files.items() if name.startswith(prefix)}
    with tempfile.TemporaryDirectory(prefix="investorch-codex-") as tmp:
        client = LocalClient(binary, Path(tmp).resolve())
        report = {
            "client": client.command("--version").strip(),
            "platform": platform.system(),
            "sha256": digest(content),
        }
        return report | lifecycle(client, content, expected) | {"status": "passed"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--codex", type=Path, required=True, help="Path to a trusted local Codex CLI")
    args = parser.parse_args()
    try:
        result = qualify(args.archive, args.codex)
    except (KeyError, FileNotFoundError, TimeoutError, subprocess.TimeoutExpired) as error:
        detail = {"status": "environment blocked", "error": type(error).__name__}
        raise SystemExit(json.dumps(detail)) from None
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"Client fixture command exited {error.returncode}") from None
    except (ValueError, zipfile.BadZipFile) as error:
        raise SystemExit(str(error)) from None
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
