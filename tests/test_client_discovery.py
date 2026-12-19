import tempfile
import unittest
from pathlib import Path

from scripts import codex_package, package, smoke_codex


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        work = Path(tmp.name).resolve()
        self.profile = work / "profile"
        self.root = self.profile / "arbitrary root"
        self.skills = []
        for name in sorted(package.SKILL_NAMES):
            path = self.root / "skills" / name / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("Example")
            self.skills.append(
                {
                    "name": f"investorch:{name}",
                    "pluginId": codex_package.SELECTOR,
                    "enabled": True,
                    "path": str(path),
                }
            )
        self.manual = {"name": "investorch", "enabled": True, "path": str(work / "manual")}

    def test_locates_current_cache_without_reading_manual_copies(self):
        entries = [*self.skills, self.manual]
        self.assertEqual(smoke_codex.installed_root(entries, self.profile, True), self.root)
        self.assertIsNone(smoke_codex.installed_root([self.manual], self.profile, False))
        with self.assertRaises(ValueError):
            smoke_codex.installed_root(entries, self.profile, False)

    def test_missing_duplicate_unrelated_or_disabled(self):
        selected, *others = self.skills
        for entries in (
            others,
            [*self.skills, selected],
            [*others, selected | {"pluginId": "another-source"}],
            [*others, selected | {"enabled": False}],
            [*others, selected | {"path": others[0]["path"]}],
        ):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                smoke_codex.installed_root(entries, self.profile, True)
        with self.assertRaises(ValueError):
            smoke_codex.installed_root(self.skills, self.profile / "different", True)

    def test_archive_is_verified_before_starting_a_client(self):
        archive = self.profile / "wrong.zip"
        archive.write_bytes(package.pack({"unexpected": b"data"}))
        with self.assertRaisesRegex(ValueError, "Unexpected archive"):
            smoke_codex.qualify(archive, self.profile / "must-not-run")
