import json
import unittest

from scripts.core_contract import CAPABILITIES, CORE, require_core
from scripts.package import ROOT
from tests.core_versions import MINIMUM, NEXT_PATCH, SUPPORTED, stable_versions


class CoreContractTests(unittest.TestCase):
    def setUp(self):
        self.reply = {
            "ok": True,
            "schema_version": 1,
            "data": {"schema_version": 1, "version": NEXT_PATCH, "capabilities": [*CAPABILITIES, "new-feature"]},
        }

    def test_stable_versions_follow_declared_interval(self):
        for version in stable_versions():
            with self.subTest(version=version):
                self.reply["data"]["version"] = version
                if version in SUPPORTED:
                    self.assertEqual(require_core(self.reply, set(CAPABILITIES)), version)
                else:
                    with self.assertRaisesRegex(ValueError, "stable"):
                        require_core(self.reply, set(CAPABILITIES))

    def test_manifest_minimum_and_missing_capabilities(self):
        manifest = json.loads((ROOT / "manifest.json").read_bytes())
        self.assertEqual(manifest["core"], CORE)
        required = set(manifest["capabilities"])
        self.reply["data"]["version"] = MINIMUM
        self.assertEqual(require_core(self.reply, required), MINIMUM)
        for name in required:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                self.reply["data"]["capabilities"] = sorted(required - {name})
                require_core(self.reply, required)

    def test_incompatible_replies(self):
        series, patch = MINIMUM.rsplit(".", 1)
        for version in [
            f"{series}.0{patch}",
            f"{series}.0{int(patch) + 1}",
            f"{MINIMUM}rc1",
            f"{NEXT_PATCH}-dev",
            f"{NEXT_PATCH}+custom",
            f"{NEXT_PATCH}.0",
            series,
            None,
        ]:
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "stable"):
                require_core(self.reply | {"data": self.reply["data"] | {"version": version}}, {"portfolio"})
        for field, value in [("ok", None), ("ok", False), ("ok", 1), ("ok", "true"), ("data", None)]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                require_core(self.reply | {field: value}, {"portfolio"})
        for schema in [True, 1.0, "1", 2, None]:
            with self.subTest(location="envelope", schema=schema), self.assertRaisesRegex(ValueError, "schema"):
                require_core(self.reply | {"schema_version": schema}, {"portfolio"})
            with self.subTest(location="data", schema=schema), self.assertRaisesRegex(ValueError, "schema"):
                require_core(self.reply | {"data": self.reply["data"] | {"schema_version": schema}}, {"portfolio"})
        for caps in [[], ["backtest"], "portfolio", ["portfolio", None], {"portfolio": True}]:
            with self.subTest(caps=caps), self.assertRaisesRegex(ValueError, "capabilities"):
                require_core(self.reply | {"data": self.reply["data"] | {"capabilities": caps}}, {"portfolio"})
