import json
import unittest

from scripts.core_contract import CAPABILITIES, CORE, require_core
from scripts.package import ROOT


class CoreContractTests(unittest.TestCase):
    def setUp(self):
        self.reply = {
            "ok": True,
            "schema_version": 1,
            "data": {"schema_version": 1, "version": "0.5.123", "capabilities": [*CAPABILITIES, "new-feature"]},
        }

    def test_stable_patch_and_extra_capabilities(self):
        self.assertEqual(require_core(self.reply, set(CAPABILITIES)), "0.5.123")

    def test_first_service_release_and_missing_capabilities(self):
        manifest = json.loads((ROOT / "manifest.json").read_bytes())
        self.assertEqual(manifest["core"], CORE)
        required = set(manifest["capabilities"])
        self.assertTrue({"service", "backtest_tasks"} <= required)
        self.reply["data"]["version"] = "0.5.0"
        self.assertEqual(require_core(self.reply, required), "0.5.0")
        for name in required:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                self.reply["data"]["capabilities"] = sorted(required - {name})
                require_core(self.reply, required)

    def test_incompatible_replies(self):
        for version in [
            "0.3.9",
            "0.4.0",
            "0.4.1",
            "0.4.123",
            "0.5.00",
            "0.5.01",
            "0.6.0",
            "0.5.0rc1",
            "0.5.1-dev",
            "0.5.1+custom",
            "0.5.3.0",
            "0.5",
            None,
        ]:
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "stable"):
                require_core(self.reply | {"data": self.reply["data"] | {"version": version}}, {"portfolio"})
        for field in ["ok", "schema_version", "data"]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                require_core(self.reply | {field: None}, {"portfolio"})
        for schema in [True, 1.0, "1", 2, None]:
            with self.subTest(schema=schema), self.assertRaisesRegex(ValueError, "schema"):
                require_core(self.reply | {"data": self.reply["data"] | {"schema_version": schema}}, {"portfolio"})
        for caps in [[], ["backtest"], "portfolio", [None], {}]:
            with self.subTest(caps=caps), self.assertRaisesRegex(ValueError, "capabilities"):
                require_core(self.reply | {"data": self.reply["data"] | {"capabilities": caps}}, {"portfolio"})
