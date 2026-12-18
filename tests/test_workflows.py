import ast
import json
import re
import runpy
import subprocess
import sys
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from scripts.package import ROOT

SKILLS = ROOT / "skills"


class WorkflowTests(unittest.TestCase):
    def test_documented_inputs_parse(self):
        for document in SKILLS.rglob("*.md"):
            blocks = re.findall(r"^```(json|sh|python)\n([\s\S]*?)\n```$", document.read_text(), re.MULTILINE)
            for kind, source in blocks:
                with self.subTest(document=document, kind=kind):
                    if kind == "json":
                        self.assertIsInstance(json.loads(source), dict)
                    elif kind == "python":
                        ast.parse(source)
                    else:
                        subprocess.run(["sh", "-n"], input=source, text=True, check=True)

    def test_trade_example_matches_stdin(self):
        docs = SKILLS / "investorch-portfolio/references"
        worked = (docs / "examples.md").read_text().split("```json\n", 1)[1].split("\n```", 1)[0]
        stdin = (docs / "operations.md").read_text().split("<<'JSON'\n", 1)[1].split("\nJSON", 1)[0]
        self.assertEqual(json.loads(worked), json.loads(stdin))

    def test_fixed_observer(self):
        checker = runpy.run_path(str(SKILLS / "qmt-strategy/scripts/check_observation.py"))
        report = checker["check"]()
        self.assertEqual(report["pure_math_cases"], 8)
        self.assertEqual(report["simulated_callbacks"], 5)
        self.assertEqual(report["qmt_runtime"], "not_executed")

    def test_monthly_momentum_retries_a_blocked_exit_on_actual_holdings(self):
        for horizon in (20, 60):
            with self.subTest(horizon=horizon):
                self.check_momentum(horizon)

    def check_momentum(self, horizon):
        first, second = "600000.XSHG", "000001.XSHE"
        bad_history = None
        orders = []
        context = SimpleNamespace(now=date(2025, 1, 2))
        stocks = []
        rises = {first: 1, second: 2}

        def history(stock, count, frequency, field, **options):
            self.assertEqual((count, frequency, field), (horizon + 1, "1d", "close"))
            self.assertEqual(options, {"skip_suspended": False, "include_now": False, "adjust_type": "pre"})
            if bad_history is not None:
                return bad_history
            return [10] * horizon + [10 + rises[stock]]

        api = SimpleNamespace(
            history_bars=history,
            get_position=lambda stock: SimpleNamespace(quantity=100 if stock == first else 0),
            order_target_percent=lambda stock, target: orders.append((stock, target)),
            update_universe=stocks.extend,
        )
        with patch.dict(sys.modules, {"rqalpha": SimpleNamespace(api=api), "rqalpha.api": api}):
            strategy = runpy.run_path(str(SKILLS / f"rqalpha-strategy/assets/momentum{horizon}.py"))
        strategy["init"](context)
        self.assertEqual(stocks, [first, second])

        def step():
            strategy["before_trading"](context)
            strategy["handle_bar"](context, {})

        step()
        step()
        self.assertEqual(orders, [(first, 0.0), (second, 0.95)])
        context.now = date(2025, 2, 3)
        step()
        self.assertEqual(orders, [(first, 0.0), (second, 0.95)] * 2)
        rises.update({first: -1, second: 0})
        context.now = date(2025, 3, 3)
        step()
        self.assertEqual(orders[4:], [(first, 0.0)])
        context.now = date(2025, 4, 1)
        for bad_history in ([10] * horizon, [0] * (horizon + 1)):
            with self.subTest(length=len(bad_history)), self.assertRaises(ValueError):
                step()
