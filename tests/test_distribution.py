import io
import json
import re
import shutil
import stat
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from scripts import package


class DistributionTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        for name in [*package.RESOURCES, "manifest.json", "pyproject.toml"]:
            (self.root / name).parent.mkdir(exist_ok=True)
            shutil.copyfile(package.ROOT / name, self.root / name)
        shutil.copytree(package.ROOT / "skills", self.root / "skills", symlinks=True)
        self.skill = self.root / "skills" / "investorch"

    def test_independent_builds_are_identical_and_cover_all_resources(self):
        version, payload = package.inventory(self.root)
        first = package.build(self.root / "one", version, payload)
        second = package.build(self.root / "two", version, dict(reversed(payload.items())))
        self.assertEqual(first.read_bytes(), second.read_bytes())
        checksum = package.digest(first.read_bytes())
        self.assertEqual(first.with_name("SHA256SUMS").read_text(), f"{checksum}  {first.name}\n")
        with zipfile.ZipFile(first) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            files = dict(manifest["resources"])
            for name, spec in manifest["skills"].items():
                self.assertEqual(spec["path"], f"skills/{name}")
                files.update({f"skills/{name}/{key}": value for key, value in spec["files"].items()})
            self.assertEqual(set(archive.namelist()), {*files, "manifest.json"})
            for path, digest in files.items():
                self.assertEqual(package.digest(archive.read(path)), digest, path)

    def test_stale_manifest_and_version_mismatch(self):
        document = self.skill / "references/configuration.md"
        document.write_text(document.read_text() + "\nReviewed change.\n")
        with self.assertRaisesRegex(ValueError, "Stale manifest"):
            package.inventory(self.root)
        package.inventory(self.root, refresh=True)
        package.inventory(self.root)
        with self.assertRaisesRegex(ValueError, "Tag"):
            package.inventory(self.root, tag="v0.1.0-dev")

    def test_missing_unreachable_or_external_resources(self):
        extra = self.skill / "orphan.md"
        extra.write_text("Unused")
        with self.assertRaisesRegex(ValueError, "Unreferenced"):
            package.inventory_skill(self.skill)
        extra.unlink()
        file = self.skill / "references/configuration.md"
        file.unlink()
        with self.assertRaisesRegex(ValueError, "Missing resource"):
            package.inventory_skill(self.skill)
        file.write_text("[Private copy](../../config.md)")
        with self.assertRaisesRegex(ValueError, "Unsafe link"):
            package.inventory_skill(self.skill)
        file.write_text("[Mutable example](https://example.org/project/blob/main/strategy.py)")
        with self.assertRaisesRegex(ValueError, "floating"):
            package.inventory_skill(self.skill)

    def test_reject_linked_file_or_folder(self):
        link = self.skill / "linked"
        for target in (self.skill / "SKILL.md", self.skill / "references"):
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "Unsafe resource"):
                package.inventory_skill(self.skill)
            link.unlink()

    def test_limits_precede_resource_loading(self):
        overflow = self.skill / "large"
        with overflow.open("wb") as stream:
            stream.truncate(package.MAX_FILE + 1)
        with self.assertRaisesRegex(ValueError, "Oversized"):
            package.inventory_skill(self.skill)
        overflow.unlink()
        for i in range(package.MAX_ENTRIES):
            (self.skill / f"{i}.txt").touch()
        with self.assertRaisesRegex(ValueError, "Too many"):
            package.inventory_skill(self.skill)

    def test_metadata_contract(self):
        entry = self.skill / "SKILL.md"
        original = entry.read_text()
        for modified in (
            original.replace("name: investorch", "name: copied"),
            original.replace("name: investorch", "name: copied\nname: investorch"),
            original.replace("metadata:", "metadata:\n  version: latest"),
            original.replace("metadata:", "metadata:   ["),
            re.sub(r"version: [^\n]+", 'version: "latest"', original),
            original.split("\n---\n")[0] + "\n---\n",
            original + "x" * 100_000,
        ):
            with self.assertRaises(ValueError):
                package.skill_version(self.skill.name, modified.encode())

    def test_duplicate_links_and_path_aliases_in_archive(self):
        payload = {"a": b"good"}
        for name, mode, count in [
            ("a", stat.S_IFREG, 2),
            ("a", stat.S_IFLNK, 1),
            ("../a", stat.S_IFREG, 1),
            ("/a", stat.S_IFREG, 1),
            ("b/../a", stat.S_IFREG, 1),
            ("b\\a", stat.S_IFREG, 1),
        ]:
            buffer = io.BytesIO()
            with warnings.catch_warnings(), zipfile.ZipFile(buffer, "w") as archive:
                warnings.simplefilter("ignore", UserWarning)
                for _ in range(count):
                    item = zipfile.ZipInfo(name)
                    item.external_attr = (mode | 0o644) << 16
                    archive.writestr(item, b"good")
            with self.subTest(name=name, mode=mode, count=count), self.assertRaises(ValueError):
                package.verify(buffer.getvalue(), payload)

    def test_tampered_or_incomplete_archive(self):
        payload = {"a": b"good"}
        for content in ({}, {"a": b"evil"}, {"a": b"good", "extra": b"extra"}):
            with self.assertRaises(ValueError):
                package.verify(package.pack(content), payload)
        with self.assertRaises(ValueError):
            package.verify(package.pack(payload) + b"ignored trailer", payload)
