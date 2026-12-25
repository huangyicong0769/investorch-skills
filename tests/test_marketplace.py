import io
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import package
from scripts.publish_marketplace import publish


class MarketplaceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name).resolve()
        self.remote = self.work / "remote.git"
        self.git("init", "--bare", "--initial-branch=main", str(self.remote))
        self.dist = self.work / "dist"
        self.version, self.payload = package.inventory(package.ROOT)
        package.release(self.dist, self.version, self.payload)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.work)

    def origin(self, *args):
        return self.git("--git-dir", str(self.remote), *args)

    def publish(self):
        publish(package.ROOT, self.dist, f"v{self.version}", str(self.remote))

    def test_first_release_only_publishes_the_exact_plugin_archive(self):
        self.publish()
        self.assertEqual(self.origin("for-each-ref", "--format=%(refname)"), b"refs/heads/codex-marketplace\n")
        content = self.origin("archive", "--format=zip", "codex-marketplace")
        with (
            zipfile.ZipFile(io.BytesIO(content)) as branch,
            zipfile.ZipFile(self.dist / f"investorch-codex-{self.version}.zip") as release,
        ):
            files = {name: branch.read(name) for name in branch.namelist() if not name.endswith("/")}
            self.assertEqual(files, {name: release.read(name) for name in release.namelist()})

    def test_incomplete_or_mismatched_release_never_creates_a_branch(self):
        for path in self.dist.iterdir():
            with self.subTest(asset=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                with self.assertRaises(ValueError):
                    self.publish()
                path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "Tag"):
            publish(package.ROOT, self.dist, "v1.2.3-rc.1", str(self.remote))
        (self.dist / "SHA256SUMS").unlink()
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.origin("for-each-ref"), b"")

    def test_rerun_preserves_the_published_commit(self):
        self.publish()
        head = self.origin("rev-parse", "codex-marketplace")
        with patch.dict(os.environ, GIT_AUTHOR_DATE="2025-01-01T00:00:00Z"):
            self.publish()
        self.assertEqual(self.origin("rev-parse", "codex-marketplace"), head)

    def publish_fixture(self, version, *, changed=False):
        root = self.work / "source" / version
        for name, content in self.payload.items():
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(content)
        (root / "pyproject.toml").write_text(f'[project]\nversion = "{version}"\n')
        if changed:
            with (root / "skills/investorch/SKILL.md").open("a") as file:
                file.write("Changed content.\n")
        _, payload = package.inventory(root, refresh=True)
        dist = root / "dist"
        package.release(dist, version, payload)
        publish(root, dist, f"v{version}", str(self.remote))

    def test_new_release_advances_without_losing_history(self):
        self.publish_fixture("1.0.9")
        previous = self.origin("rev-parse", "codex-marketplace")
        self.publish_fixture("1.0.10")
        self.assertEqual(previous, self.origin("rev-parse", "codex-marketplace^"))
        self.assertIn(b'"version": "1.0.10"', self.origin("show", "codex-marketplace:plugins/investorch/plugin.json"))

    def test_older_release_cannot_roll_back_the_channel(self):
        self.publish_fixture("1.0.10")
        previous = self.origin("rev-parse", "codex-marketplace")
        self.publish_fixture("1.0.9")
        self.assertEqual(previous, self.origin("rev-parse", "codex-marketplace"))

    def test_changed_payload_needs_a_new_version(self):
        self.publish()
        previous = self.origin("rev-parse", "codex-marketplace")
        with self.assertRaisesRegex(ValueError, "different content"):
            self.publish_fixture(self.version, changed=True)
        self.assertEqual(previous, self.origin("rev-parse", "codex-marketplace"))

    def test_unrelated_branch_is_not_replaced(self):
        self.publish_fixture("1.0.9")
        other = self.work / "other"
        self.git("clone", "--quiet", "--branch", "codex-marketplace", str(self.remote), str(other))
        (other / "private.txt").write_text("Independent file")
        self.git("-C", str(other), "add", "private.txt")
        self.git(
            "-C",
            str(other),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "test: model unrelated content on the destination",
        )
        self.git("-C", str(other), "push", "-q", "origin", "codex-marketplace")
        previous = self.origin("rev-parse", "codex-marketplace")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.publish_fixture("1.0.10")
        self.assertEqual(previous, self.origin("rev-parse", "codex-marketplace"))
