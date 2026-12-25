"""Publish a verified stable release as the standalone Codex marketplace branch."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

if __package__:
    from . import codex_package, package
else:
    import codex_package
    import package

BRANCH = "codex-marketplace"
REF = f"refs/heads/{BRANCH}"


def publish(root: Path, directory: Path, tag: str, remote: str) -> None:
    version, portable = package.inventory(root, tag=tag)
    package.release(directory, version, portable, verify_only=True)
    files = codex_package.files(version, portable)
    with tempfile.TemporaryDirectory(prefix="marketplace-") as tmp:
        work = Path(tmp)

        def git(*args: str) -> str:
            return subprocess.check_output(["git", *args], cwd=work, text=True, timeout=90).strip()

        # Start with an empty index. Never check out the previous release or inherit source history.
        git("init", "--quiet", "--initial-branch", BRANCH)
        git("remote", "add", "origin", remote)
        for name, content in files.items():
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        git("add", "--force", "--", ".agents", "plugins")
        tree = git("write-tree")
        parents = []
        if git("ls-remote", "--refs", "origin", REF):
            git("fetch", "--quiet", "--no-tags", "--depth=1", "origin", REF)
            parents = ["-p", git("rev-parse", "FETCH_HEAD")]
            current = json.loads(git("show", f"FETCH_HEAD:{codex_package.PREFIX}/plugin.json"))
            index = json.loads(git("show", f"FETCH_HEAD:{codex_package.INDEX}"))
            paths = git("ls-tree", "-r", "--name-only", "FETCH_HEAD").splitlines()
            package.check(
                index.get("name") == codex_package.MARKETPLACE
                and current.get("name") == codex_package.PLUGIN
                and all(p == codex_package.INDEX or p.startswith(codex_package.PREFIX + "/") for p in paths),
                f"Unexpected content on {BRANCH}",
            )
            previous = current["version"]
            package.check(package.VERSION.fullmatch(previous) is not None, "Invalid published version")
            if tuple(map(int, previous.split("."))) > tuple(map(int, version.split("."))):
                print(f"Keeping newer version {previous}.")
                return
            if git("rev-parse", "FETCH_HEAD^{tree}") == tree:
                print(f"{BRANCH} already matches {tag}.")
                return
            package.check(version != previous, f"{tag} already published with different content")
        commit = git(
            "-c",
            "user.name=github-actions[bot]",
            "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit-tree",
            tree,
            *parents,
            "-m",
            f"chore(release): publish InvestOrch {tag} to Codex",
            "-m",
            f"Sync the verified plugin files from investorch-codex-{version}.zip.",
        )
        # A concurrent writer makes this non-fast-forward push fail.
        git("push", "--quiet", "origin", f"{commit}:{REF}")
        package.check(git("ls-remote", "--refs", "origin", REF).split()[0] == commit, "Marketplace tip changed")
        print(f"Published {tag} on {BRANCH} at {commit}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Downloaded GitHub Release assets")
    parser.add_argument("--tag", required=True)
    parser.add_argument("--remote", required=True, help="Destination Git repository URL")
    args = parser.parse_args()
    publish(package.ROOT, args.directory, args.tag, args.remote)
