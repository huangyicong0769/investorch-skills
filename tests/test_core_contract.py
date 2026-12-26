import unittest

from scripts.core_contract import require_core


class CoreContractTests(unittest.TestCase):
    def setUp(self):
        self.reply = {
            "ok": True,
            "schema_version": 1,
            "data": {"schema_version": 1, "version": "0.4.123", "capabilities": ["portfolio", "new-feature"]},
        }

    def test_stable_patch_and_extra_capabilities(self):
        self.assertEqual(require_core(self.reply, {"portfolio"}), "0.4.123")

    def test_first_release_with_quantity_only_position_transfers(self):
        self.reply["data"]["version"] = "0.4.1"
        self.assertEqual(require_core(self.reply, {"portfolio"}), "0.4.1")

    def test_incompatible_replies(self):
        for version in [
            "0.3.9",
            "0.4.0",
            "0.4.01",
            "0.5.0",
            "0.4.1rc1",
            "0.4.1-dev",
            "0.4.1+custom",
            "0.4.3.0",
            "0.4",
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
