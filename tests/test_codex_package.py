import hashlib
import io
import json
import stat
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from scripts import codex_package, package


class CodexPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.version, cls.payload = package.inventory(package.ROOT)
        cls.manifest = json.loads(cls.payload["manifest.json"])
        cls.files = codex_package.files(cls.version, cls.payload)

    def test_marketplace_and_one_self_contained_plugin(self):
        index = json.loads(self.files[".agents/plugins/marketplace.json"])
        self.assertEqual(index["name"], "investorch-skills")
        (entry,) = index["plugins"]
        self.assertEqual(entry["source"], {"source": "local", "path": "./plugins/investorch"})
        self.assertEqual(entry["name"], "investorch")
        self.assertEqual(entry["policy"], {"installation": "AVAILABLE", "authentication": "ON_INSTALL"})
        prefix = entry["source"]["path"].removeprefix("./") + "/"
        plugin = json.loads(self.files[prefix + "plugin.json"])
        self.assertEqual(plugin["name"], entry["name"])
        self.assertEqual(plugin["version"], self.manifest["version"])
        self.assertEqual(set(plugin), {"$schema", "name", "description", "version", "extensions"})
        self.assertEqual(set(plugin["extensions"]), {"com.openai"})
        settings = plugin["extensions"]["com.openai"]
        self.assertEqual(set(settings), {"interface"})
        self.assertIsInstance(settings["interface"]["displayName"], str)
        self.assertIsInstance(settings["interface"]["defaultPrompt"], list)

        expected = {".agents/plugins/marketplace.json", prefix + "plugin.json"}
        for name in ("LICENSE", "NOTICE", "ORIGIN.md", "THIRD_PARTY_NOTICES.md"):
            self.assertEqual(self.files[prefix + name], (package.ROOT / name).read_bytes())
            expected.add(prefix + name)
        self.assertEqual(set(self.manifest["skills"]), package.SKILL_NAMES)
        for key, spec in self.manifest["skills"].items():
            for path, checksum in spec["files"].items():
                source = f"skills/{key}/{path}"
                content = self.files[prefix + source]
                self.assertEqual(hashlib.sha256(content).hexdigest(), checksum)
                self.assertEqual(content, self.payload[source])
                self.assertLessEqual(package.local_links(path, content), spec["files"].keys())
                expected.add(prefix + source)
        self.assertEqual(set(self.files), expected)

    def test_untrusted_collection_members_and_version(self):
        for member in (
            "NOTICE",
            "skills/investorch/references/maintenance.md",
            "skills/qmt-strategy/assets/qmt_observation.py",
        ):
            changed = self.payload.copy()
            del changed[member]
            for candidate in (changed, self.payload | {member: b"tampered"}):
                with self.subTest(member=member), self.assertRaises(ValueError):
                    codex_package.files(self.version, candidate)
        with self.assertRaises(ValueError):
            codex_package.files(self.version, self.payload | {"skills/investorch/extra": b"extra"})
        with self.assertRaises(ValueError):
            codex_package.files(self.version + ".1", self.payload)

    def test_changed_skill_resource_has_one_source(self):
        resource = "skills/investorch/references/maintenance.md"
        before = self.payload[resource]
        after = before + b"\nA new example.\n"
        manifest = json.loads(self.payload["manifest.json"])
        manifest["skills"]["investorch"]["files"]["references/maintenance.md"] = hashlib.sha256(after).hexdigest()
        candidate = self.payload | {resource: after, "manifest.json": json.dumps(manifest).encode()}
        plugin = codex_package.files(self.version, candidate)
        self.assertEqual(
            [key for key in self.files if self.files[key] != plugin[key]], ["plugins/investorch/" + resource]
        )
        self.assertEqual(plugin["plugins/investorch/" + resource], candidate[resource])

    def test_corrupt_or_incomplete_plugin(self):
        index = ".agents/plugins/marketplace.json"
        metadata = "plugins/investorch/plugin.json"
        listing = json.loads(self.files[index])
        listing["plugins"][0]["source"]["path"] = "./"
        wrong = json.loads(self.files[metadata]) | {"version": "0.0.0-invalid"}
        variants = [
            self.files | {index: json.dumps(listing).encode()},
            self.files | {metadata: json.dumps(wrong).encode()},
            self.files | {"plugins/investorch/skills/rqalpha-strategy/assets/momentum20.py": b"changed"},
            self.files | {"plugins/investorch/.github/workflows/ci.yml": b""},
            {"wrapper/" + k: v for k, v in self.files.items()},
        ]
        for member in (
            index,
            "plugins/investorch/NOTICE",
            "plugins/investorch/skills/investorch/references/maintenance.md",
        ):
            variants.append({key: data for key, data in self.files.items() if key != member})
        for case, files in enumerate(variants):
            with self.subTest(case=case), self.assertRaises(ValueError):
                package.verify(package.pack(files), self.files)

    def test_validate_before_unpacking(self):
        for name, mode in [
            ("plugins/investorch/plugin.json", stat.S_IFREG),
            ("../elsewhere", stat.S_IFREG),
            ("/absolute", stat.S_IFREG),
            ("plugins/investorch/link", stat.S_IFLNK),
        ]:
            content = io.BytesIO(package.pack(self.files))
            with warnings.catch_warnings(), zipfile.ZipFile(content, "a") as archive:
                warnings.simplefilter("ignore", UserWarning)
                info = zipfile.ZipInfo(name)
                info.external_attr = (mode | 0o644) << 16
                archive.writestr(info, b"invalid")
            with self.subTest(name=name), self.assertRaises(ValueError):
                package.verify(content.getvalue(), self.files)

    def test_two_builds_and_complete_sorted_digests(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "one", Path(tmp) / "two"
            package.release(first, self.version, self.payload)
            package.release(second, self.version, dict(reversed(self.payload.items())))
            names = [f"investorch-{kind}-{self.version}.zip" for kind in ("codex", "skills")]
            for parent in (first, second):
                self.assertEqual(sorted(p.name for p in parent.iterdir()), ["SHA256SUMS", *names])
                expected = "".join(f"{hashlib.sha256((parent / n).read_bytes()).hexdigest()}  {n}\n" for n in names)
                self.assertEqual((parent / "SHA256SUMS").read_text(), expected)
                package.release(parent, self.version, self.payload, verify_only=True)
            for name in (*names, "SHA256SUMS"):
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            with zipfile.ZipFile(first / names[1]) as portable, zipfile.ZipFile(first / names[0]) as client:
                for key in portable.namelist():
                    if key.startswith("skills/"):
                        self.assertEqual(portable.read(key), client.read("plugins/investorch/" + key))

    def test_mixed_releases_and_invalid_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "stale.zip").touch()
            with self.assertRaisesRegex(ValueError, "empty"):
                package.release(directory, self.version, self.payload)
            self.assertFalse((directory / "SHA256SUMS").exists())
            (directory / "stale.zip").unlink()
            package.release(directory, self.version, self.payload)
            sums = directory / "SHA256SUMS"
            lines = sums.read_bytes().splitlines(keepends=True)
            for data in (lines[0], b"".join(reversed(lines)), b"".join(lines) + lines[0]):
                sums.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "SHA256SUMS"):
                    package.release(directory, self.version, self.payload, verify_only=True)
            sums.write_bytes(b"".join(lines))
            (directory / "stale.zip").touch()
            with self.assertRaisesRegex(ValueError, "Unexpected release"):
                package.release(directory, self.version, self.payload, verify_only=True)
