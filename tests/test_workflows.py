import ast
import json
import platform
import re
import runpy
import subprocess
import sys
import unittest
from contextlib import chdir
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from scripts.package import ROOT
from tests.core_versions import MINIMUM, NEXT_PATCH

SKILLS = ROOT / "skills"
STUDY_CAPABILITIES = {"portfolio", "backtest", "config", "service", "backtest_tasks"}


def version_info(*, missing=None):
    return {"version": NEXT_PATCH, "schema_version": 1, "capabilities": sorted(STUDY_CAPABILITIES - {missing})}


def cli_response(data):
    body = json.dumps({"ok": True, "schema_version": 1, "data": data})
    return subprocess.CompletedProcess([], 0, body, "")


def study_config(workspace, bundle):
    return {
        "workspace_dir": str(workspace),
        "rqalpha_bundle_dir": str(bundle),
        "values": {"backtest": {"use_cnequity": False}},
    }


class WorkflowTests(unittest.TestCase):
    def study(self):
        with patch.object(sys, "path", [str(ROOT / "examples"), *sys.path]):
            study_class = runpy.run_path(str(ROOT / "examples/offline_study.py"))["Study"]
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return study_class(Path(temporary.name).resolve() / "demo", "unused")

    def test_study_uses_reported_capabilities_and_paths(self):
        study = self.study()
        workspace = study.root / "custom/work"
        workspace.mkdir(parents=True)
        bundle = study.root / "quotes/daily"
        reported = version_info()
        replies = [reported, {}, {"state": "stopped"}, study_config(workspace, bundle)]
        with patch("subprocess.run", side_effect=map(cli_response, replies)) as run:
            self.assertEqual(study.initialize(), reported["version"])
        instance = ["--root", str(study.root), "--json"]
        self.assertEqual(
            [call.args[0] for call in run.call_args_list],
            [
                [study.cli, "version", "--json"],
                [study.cli, "init", *instance],
                [study.cli, "service", "status", *instance],
                [study.cli, "config", "show", *instance],
            ],
        )
        self.assertTrue(study.initialized)
        self.assertEqual((study.workspace, study.bundle), (workspace, bundle))

    def test_study_rejects_a_running_service_after_offline_init(self):
        study = self.study()
        replies = [
            cli_response(version_info()),
            cli_response({}),
            cli_response({"state": "running"}),
            AssertionError("Study continued after offline initialization started Core"),
        ]
        with patch("subprocess.run", side_effect=replies) as run, self.assertRaisesRegex(ValueError, "started Core"):
            study.initialize()
        instance = ["--root", str(study.root), "--json"]
        status = [study.cli, "service", "status", *instance]
        self.assertEqual(run.call_args.args[0], status)

        still_running = [{"state": "running"}, {}, {"state": "running"}]
        with (
            patch("subprocess.run", side_effect=map(cli_response, still_running)),
            self.assertRaisesRegex(ValueError, "still running"),
        ):
            study.stop()

        cleanup = [{"state": "running"}, {}, {"state": "stopped"}]
        with patch("subprocess.run", side_effect=map(cli_response, cleanup)) as run:
            study.stop()
        self.assertEqual(
            [call.args[0] for call in run.call_args_list],
            [status, [study.cli, "service", "stop", "--wait", *instance], status],
        )

    def test_study_requires_capabilities_before_init(self):
        for missing in sorted(STUDY_CAPABILITIES):
            with self.subTest(missing=missing):
                study = self.study()
                reply = cli_response(version_info(missing=missing))
                replies = [reply, AssertionError(f"Study continued without {missing}")]
                with patch("subprocess.run", side_effect=replies) as call:
                    with self.assertRaisesRegex(ValueError, missing):
                        study.initialize()
                    study.stop()
                self.assertEqual(call.call_count, 1)
                self.assertEqual(call.call_args.args[0], [study.cli, "version", "--json"])
                self.assertFalse(study.initialized)

    def test_study_confines_synthetic_data_to_a_separate_directory(self):
        study = self.study()
        workspace = study.root / "projects/work"
        workspace.mkdir(parents=True)
        (study.root / "escape").symlink_to(study.output, target_is_directory=True)
        reply = version_info()
        for path in [
            study.output / "outside",
            study.root / "escape/bundle",
            workspace / "data",
            workspace.parent,
            Path("relative"),
        ]:
            config = study_config(workspace, path)
            with (
                self.subTest(path=path),
                chdir(study.root),  # Keep the relative path inside the instance so only its form is invalid.
                patch.object(study, "call", side_effect=[reply, {}, {"state": "stopped"}, config]),
                self.assertRaisesRegex(ValueError, "outside|separate"),
            ):
                study.initialize()

    def test_offline_study_compares_the_actual_fee_model_with_the_request(self):
        with patch.object(sys, "path", [str(ROOT / "examples"), *sys.path]):
            verify = runpy.run_path(str(ROOT / "examples/offline_study.py"))["verify_engine_runtime"]
        requested = {"stock_min_commission": 5, "stock_commission_multiplier": 1, "tax_multiplier": 1}
        observed = {
            "observed_at": "POST_SYSTEM_INIT",
            "config": requested,
            "stock_cost": {"min_commission": 5, "commission_multiplier": 1, "tax_multiplier": 1},
        }
        verify(requested, observed)
        for actual in (
            None,
            observed | {"stock_cost": None},
            observed | {"stock_cost": observed["stock_cost"] | {"min_commission": 17}},
        ):
            with self.subTest(actual=actual), self.assertRaises(ValueError):
                verify(requested, actual)

    def test_offline_study_checks_worker_observations_against_the_selected_runtime(self):
        with patch.object(sys, "path", [str(ROOT / "examples"), *sys.path]):
            verify = runpy.run_path(str(ROOT / "examples/offline_study.py"))["verify_worker"]
        service = {
            "pid": 1,
            "python_executable": "/example/python",
            "python": platform.python_version(),
            "version": MINIMUM,
        }
        request = {"engine_version": "requested-engine", "strategy_sha256": "abc"}
        worker = {
            "pid": 2,
            "python_executable": service["python_executable"],
            "python_version": service["python"],
            "core_version": service["version"],
            "rqalpha_version": request["engine_version"],
            "strategy_sha256": request["strategy_sha256"],
        }
        status = {"worker": worker, "python_executable": service["python_executable"]}
        verify(service, status, request)
        for key in worker:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(service, status | {"worker": worker | {key: 1 if key == "pid" else "different"}}, request)
        with self.assertRaises(ValueError):
            verify(service, status | {"python_executable": "/other/python"}, request)
        other_python = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro + 1}"
        for field, value in (("python_executable", "/other/python"), ("python", other_python), ("version", NEXT_PATCH)):
            with self.subTest(service_field=field), self.assertRaises(ValueError):
                verify(service | {field: value}, status, request)

    def test_manifest_covers_study_and_offline_maintenance(self):
        manifest = json.loads((ROOT / "manifest.json").read_bytes())
        required = set(manifest["capabilities"])
        self.assertLessEqual(STUDY_CAPABILITIES, required)
        self.assertLessEqual({"doctor", "migrate", "backup"}, required)

    def test_offline_study_only_accepts_the_chart_font_fallback(self):
        with patch.object(sys, "path", [str(ROOT / "examples"), *sys.path]):
            verify = runpy.run_path(str(ROOT / "examples/offline_study.py"))["verify_diagnostics"]
        warning = "[2026-12-18 12:00:00.123456] WARN: system_log: PLOT: Missing Chinese fonts. Fallback to English.\n"
        clean = dict(warning_count=0, error_count=0, preview="", preview_truncated=False)
        font = dict(clean, warning_count=1, preview=warning)
        verify(clean, "")
        verify(font, "[date] INFO: system_log: started\n" + warning)
        other = warning.replace("system_log", "user_log")
        for report, log in (
            (dict(clean, error_count=1), ""),
            (dict(font, preview_truncated=True), warning),
            (dict(font, preview=other), other),
            (dict(font, warning_count=2, preview=warning * 2), warning * 2),
            (font, ""),
            (clean, warning),
            (font, other),
        ):
            with self.subTest(report=report, log=log), self.assertRaises(ValueError):
                verify(report, log)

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
