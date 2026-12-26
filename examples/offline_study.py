"""Run the packaged workflows against generated data in a new, isolated directory."""

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from synthetic_bundle import BENCHMARK, CASH, END, START, STOCKS, price, sessions, write_bundle

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from core_contract import require_core

SKILLS = Path(__file__).resolve().parents[1] / "skills"
WINDOWS = (20, 60)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class Study:
    """Use only the installed command for business operations."""

    def __init__(self, output: Path, cli: str, skills: Path = SKILLS):
        self.skills = skills.resolve(strict=True)
        self.output = output
        self.root = output / "instance"
        self.workspace: Path
        self.bundle: Path
        self.cli = str(Path(cli).absolute())
        self.initialized = False
        home = output / "home"
        output.mkdir(mode=0o700)
        home.mkdir()
        (home / ".rqalpha").mkdir()
        (home / ".rqalpha/config.yml").write_text("base:\n  rqdatac_uri: disabled\n", encoding="utf-8")
        self.environment = {"HOME": str(home), "PATH": os.environ.get("PATH", os.defpath), "PYTHONUTF8": "1"}

    def call(self, *arguments: str, fields: dict | None = None) -> dict:
        args = [self.cli, *arguments]
        if fields is not None:
            args += ["--input", "-"]
        if arguments != ("version",):
            args += ["--root", str(self.root)]
        args.append("--json")
        result = subprocess.run(
            args,
            input=json.dumps(fields) if fields is not None else "",
            text=True,
            capture_output=True,
            cwd=self.output,
            env=self.environment,
            timeout=120,
            check=False,
        )
        trace = {
            "argv": ["investorch", *["$ROOT" if arg == str(self.root) else arg for arg in args[1:]]],
            "stdin": fields,
            "exit": result.returncode,
            "stdout": result.stdout.replace(str(self.output), "$OUT"),
            "stderr": result.stderr.replace(str(self.output), "$OUT"),
        }
        with (self.output / "transcript.jsonl").open("a", encoding="utf-8") as stream:
            print(json.dumps(trace, ensure_ascii=False), file=stream)
        result.check_returncode()
        reply = json.loads(result.stdout)
        if arguments == ("version",):
            require_core(reply, {"portfolio", "backtest", "config", "service", "backtest_tasks"})
        else:
            require(reply["ok"] is True and reply["schema_version"] == 1, "Expected success with schema 1")
        return reply["data"]

    def initialize(self) -> str:
        version = self.call("version")
        self.call("init")
        self.initialized = True
        require(self.call("service", "status")["state"] == "stopped", "Offline initialization started Core")
        config = self.call("config", "show")
        require(self.root.is_dir() and not self.root.is_symlink(), "Expected a fresh instance")
        self.workspace = self.local_directory(config["workspace_dir"])
        self.bundle = self.local_directory(config["rqalpha_bundle_dir"])
        require(self.workspace.is_dir(), "Missing workspace")
        require(
            not self.bundle.is_relative_to(self.workspace) and not self.workspace.is_relative_to(self.bundle),
            "Workspace and generated data must be separate",
        )
        require(config["values"]["backtest"]["use_cnequity"] is False, "Native bundle required")
        return version["version"]

    def stop(self) -> None:
        if self.initialized and self.call("service", "status")["state"] != "stopped":
            self.call("service", "stop", "--wait")
            require(self.call("service", "status")["state"] == "stopped", "Study service still running")

    def local_directory(self, value: str) -> Path:
        """Only generate data inside this study's private instance."""
        path = Path(value)
        root = self.root.resolve()
        require(path.is_absolute() and root in path.resolve().parents, "Path outside the study instance")
        return path.resolve()

    def purchase(self) -> dict:
        created = self.call("portfolio", "create", "--name", "Core", "--base-currency", "CNY")
        pid = created["portfolio"]["portfolio_id"]
        self.call(
            "portfolio", "initialize", pid, fields={"cash": "10000.00", "effective_at": "2025-01-01T09:00:00+08:00"}
        )
        matches = self.call("portfolio", "list", "--include-archived")["portfolios"]
        require(len(matches) == 1 and matches[0]["portfolio_id"] == pid, "Unexpected portfolio identity")
        require(
            matches[0]["status"] == "ACTIVE" and matches[0]["base_currency"] == "CNY", "Unexpected status or currency"
        )
        state = self.call("portfolio", "show", pid)["state"]
        require(Decimal(state["cash"]["CNY"]) == 10000 and not state["holdings"], "Check opening state")
        page = self.call("portfolio", "ledger", pid, "--limit", "50")
        require(page["total"] == page["returned"] == 1 and not page["has_older"], "Check initial history")
        require(page["entries"][0]["entry_type"] == "OPENING_CASH", "Unexpected first entry")

        # Use the exact input from the published worked example.
        worked = (self.skills / "investorch-portfolio/references/examples.md").read_text(encoding="utf-8")
        trade = json.loads(worked.split("```json\n", 1)[1].split("\n```", 1)[0])
        receipt = self.call("portfolio", "trade", pid, fields=trade)
        state = self.call("portfolio", "show", pid)["state"]
        page = self.call("portfolio", "ledger", pid, "--limit", "1")
        require(page["has_older"] and page["total"] == 2 and page["returned"] == 1, "Expected the latest entry")
        entry = page["entries"][0]
        require(entry["operation_id"] == receipt["operation_id"], "Operation mismatch")
        require(entry["entry_id"] == receipt["entries"][0]["entry_id"] and entry["sequence"] == 2, "Entry mismatch")
        require(entry["entry_type"] == "TRADE" and entry["source"] == "cli", "Unexpected entry origin")
        require(entry["effective_at"] == trade["effective_at"], "Transaction time mismatch")
        expected = {key: trade[key] for key in ("side", "quantity", "price", "commission", "tax", "other_fee")}
        expected["instrument"] = {"code": trade["code"], "market": trade["market"]}
        require(entry["payload"] == expected, "Transaction payload mismatch")
        require(state == receipt["states"][pid] and Decimal(state["cash"]["CNY"]) == 8995, "Cash mismatch")
        (holding,) = state["holdings"]
        require(holding["instrument"] == expected["instrument"], "Holding identity mismatch")
        require(Decimal(holding["quantity"]) == 100 and Decimal(holding["total_cost"]) == 1005, "Holding mismatch")
        require(Decimal(holding["average_cost"]) == Decimal("10.05"), "Cost basis mismatch")
        return {"operation_id": receipt["operation_id"], "entry_id": entry["entry_id"], "state": state}

    def compare(self) -> list[dict]:
        service = self.call("service", "status")["service"]
        write_bundle(self.bundle)
        ids = [*STOCKS, BENCHMARK]
        symbols = [part for symbol in ids for part in ("--symbol", symbol)]
        coverage = self.call("backtest", "inspect", *symbols)
        require(coverage["available"] and coverage["source"] == "rqalpha_bundle", "Native data unavailable")
        require([s["order_book_id"] for s in coverage["symbols"]] == ids, "Incorrect instruments")
        for item in coverage["symbols"]:
            require(item["exists"] and item["bar_start"] == "2024-09-02" and item["bar_end"] >= END, "Coverage gap")
        work = self.workspace / "momentum-example"
        work.mkdir()
        results = []
        for window in WINDOWS:
            detached = window == 60
            source = self.skills / f"rqalpha-strategy/assets/momentum{window}.py"
            strategy = f"momentum-example/{source.name}"
            shutil.copyfile(source, self.workspace / strategy)
            submission = self.call(
                "backtest",
                "run",
                strategy,
                "--start",
                START,
                "--end",
                END,
                "--initial-cash",
                str(CASH),
                "--benchmark",
                BENCHMARK,
                *(("--detach",) if detached else ()),
            )
            run_id = submission["run_id"]
            if detached:
                require(submission["status"] in {"QUEUED", "RUNNING", "SUCCEEDED"}, "Submission failed")
                listed = self.call("backtest", "list")["runs"]
                require(sum(item["run_id"] == run_id for item in listed) == 1, "Missing or duplicate detached run")
                completed = self.call("backtest", "wait", run_id, "--timeout", "90")
            else:
                completed = submission
            status = self.call("backtest", "status", run_id)
            saved = self.call("backtest", "show", run_id)
            for reply in (completed, status, saved):
                require(reply["status"] == "SUCCEEDED" and reply["run_id"] == run_id, "Task status mismatch")
            require(completed["worker"] == status["worker"] == saved["worker"], "Worker observation differs")
            if detached:
                require(completed["python_executable"] == status["python_executable"], "Worker selection differs")
            else:
                for key in ("artifacts", "engine_version", "runtime", "engine_runtime", "summary", "diagnostics"):
                    require(submission[key] == saved[key], f"Run and readback differ for {key}")
            verify_worker(service, status, saved["request"])
            results.append(verify_run(window, self.workspace, saved))

        require(results[0]["run_id"] != results[1]["run_id"], "Expected distinct runs")
        require(results[0]["worker_pid"] != results[1]["worker_pid"], "Expected independent workers")
        require(results[0]["engine_version"] == results[1]["engine_version"], "Engine changed between runs")
        require(results[0]["runtime"] == results[1]["runtime"], "Controls changed between runs")
        require(results[0]["engine_runtime"] == results[1]["engine_runtime"], "Engine environment changed between runs")
        with (self.output / "comparison.csv").open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[field for field in results[0] if field not in ("runtime", "engine_runtime")],
                extrasaction="ignore",
            )
            writer.writeheader()
            writer.writerows(results)
        return results

    def observe(self) -> dict:
        skill = self.skills / "qmt-strategy"
        source = skill / "assets/qmt_observation.py"
        output = self.workspace / "qmt-observation/qmt_observation.py"
        output.parent.mkdir()
        shutil.copyfile(source, output)
        require(output.read_bytes() == source.read_bytes(), "Observer copy differs")
        result = subprocess.run(
            [sys.executable, "-IB", str(skill / "scripts/check_observation.py")],
            check=True,
            cwd=self.output,
            capture_output=True,
            text=True,
            env=self.environment,
            timeout=30,
        )
        report = json.loads(result.stdout)
        require(report["syntax"] == "pass" and report["qmt_runtime"] == "not_executed", "Observer check failed")
        return {"file": output.relative_to(self.output).as_posix(), **report}


def verify_worker(service: dict, status: dict, request: dict) -> None:
    """The fresh study has no worker override. Check the actual artifacts against that selection."""
    worker = status["worker"]
    require(worker["pid"] != service["pid"], "Backtest ran in the service process")
    require(
        worker["python_executable"] == status["python_executable"] == service["python_executable"],
        "Unexpected worker interpreter",
    )
    require(worker["core_version"] == service["version"], "Core version mismatch")
    require(worker["python_version"] == service["python"], "Python version mismatch")
    require(worker["rqalpha_version"] == request["engine_version"], "RQAlpha version mismatch")
    require(worker["strategy_sha256"] == request["strategy_sha256"], "Worker entry differs from submission")


def verify_diagnostics(diagnostics: dict, log: str) -> None:
    """Allow only RQAlpha's chart font fallback on a headless installation."""
    warnings = [line for line in log.splitlines() if "] WARN: " in line]
    require(diagnostics["error_count"] == 0, "Inspect native execution log for errors")
    require(diagnostics["warning_count"] == len(warnings), "Warning count differs from execution log")
    require(not diagnostics["preview_truncated"], "Incomplete diagnostic preview")
    require(diagnostics["preview"].splitlines() == warnings, "Diagnostic preview differs from execution log")
    if warnings:
        require(
            len(warnings) == 1
            and re.fullmatch(
                r"\[[^\]]+\] WARN: system_log: PLOT: Missing Chinese fonts\. Fallback to English\.", warnings[0]
            ),
            "Unexpected warning in native execution log",
        )


def verify_engine_runtime(runtime: dict, observed: dict | None) -> None:
    require(
        isinstance(observed, dict) and observed.get("observed_at") == "POST_SYSTEM_INIT", "Missing engine observation"
    )
    settings = observed["config"]
    for name, value in runtime.items():
        expected = "CURRENT_BAR_CLOSE" if name == "matching_type" and value == "current_bar" else value
        require(settings.get(name) == expected, f"Unexpected initialized setting: {name}")
    model = observed.get("stock_cost")
    require(isinstance(model, dict), "Unknown stock fee model")
    for name in ("min_commission", "commission_multiplier", "tax_multiplier"):
        requested = name if name == "tax_multiplier" else "stock_" + name
        require(model.get(name) == runtime[requested], f"Unexpected stock fee model: {name}")


def verify_run(window: int, workspace: Path, saved: dict) -> dict:
    files = {key: workspace / name for key, name in saved["artifacts"].items() if key != "result_dir"}
    for file in files.values():
        require(file.resolve().is_relative_to(workspace) and file.is_file(), "Expected a workspace artifact")

    request = read_json(files["request"])
    require(saved["request"] == request and request["run_id"] == saved["run_id"], "Saved request mismatch")
    required = {
        "engine": "rqalpha",
        "data_source": "rqalpha_bundle",
        "start_date": START,
        "end_date": END,
        "initial_cash": CASH,
        "benchmark": BENCHMARK,
        "strategy_path": f"momentum-example/momentum{window}.py",
    }
    require(required.items() <= request.items(), "Unexpected study definition")
    engine_version = request["engine_version"]
    require(
        isinstance(engine_version, str) and engine_version and engine_version == saved["engine_version"],
        "Inconsistent engine version",
    )
    source = files["strategy"].read_bytes()
    require(source == (workspace / request["strategy_path"]).read_bytes(), "Source file changed")
    digest = hashlib.sha256(source).hexdigest()
    require(digest == request["strategy_sha256"], "Snapshot hash mismatch")
    runtime = request["runtime"]
    require(isinstance(runtime, dict) and runtime and runtime == saved["runtime"], "Policy mismatch")
    observed = read_json(files["engine_runtime"])
    require(observed == saved["engine_runtime"], "Saved observation mismatch")
    verify_engine_runtime(runtime, observed)
    summary = read_json(files["summary"])
    require(summary == saved["summary"], "Saved metrics differ")
    diagnostics = read_json(files["diagnostics"])
    require(diagnostics == saved["diagnostics"], "Saved diagnostic mismatch")
    require(diagnostics["status"] == "completed", "Incomplete run")
    verify_diagnostics(diagnostics, files["execution_log"].read_text(encoding="utf-8"))
    fills, final_value = verify_behavior(window, files)
    require(math.isclose(summary["total_value"], final_value), "Final value mismatch")
    require(math.isclose(summary["total_returns"], final_value / CASH - 1), "Return mismatch")
    return {
        "synthetic": True,
        "window": window,
        "run_id": saved["run_id"],
        "worker_pid": saved["worker"]["pid"],
        "sha256": digest,
        "fills": fills,
        "font_fallback": diagnostics["warning_count"] == 1,
        "final_value": round(final_value, 4),
        "total_return": summary["total_returns"],
        "max_drawdown": summary["max_drawdown"],
        "runtime": runtime,
        "engine_runtime": observed,
        "engine_version": engine_version,
    }


def verify_behavior(window: int, files: dict[str, Path]) -> tuple[int, float]:
    """Recompute signals and reconcile all 261 artificial trading days for each case."""

    def rows(table):
        with files[table].open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    fills = rows("trades")
    require(bool(fills), "The synthetic study should produce fills")
    by_date = defaultdict(list)
    for fill in fills:
        by_date[fill["trading_datetime"][:10]].append(fill)
    observed = [rows(name) for name in ("stock_positions", "stock_account", "portfolio", "benchmark_portfolio")]
    series = [(n, day.isoformat()) for n, day in enumerate(sessions()) if START <= day.isoformat() <= END]
    require(len(series) == 261 and series[0][0] >= window + 1, "Unexpected calendar or warmup")
    held = defaultdict(int)
    balance = float(CASH)
    previous_month = None
    for (n, day), position, account, portfolio, benchmark in zip(series, *observed, strict=True):
        require(all(row["date"] == day for row in (position, account, portfolio, benchmark)), "Trading date mismatch")
        monthly = day[:7] != previous_month
        if monthly:
            previous_month = day[:7]
            score, winner = max((price(s, n - 1) / price(s, n - window - 1) - 1, s) for s in STOCKS)
            require(score > 0, "Expected one positive synthetic winner")
        costs = 0.0
        for fill in by_date.pop(day, []):
            symbol, side = fill["order_book_id"], fill["side"]
            require(monthly and side in {"BUY", "SELL"} and symbol in STOCKS, "Unexpected fill")
            quantity, execution = int(fill["last_quantity"]), float(fill["last_price"])
            require(quantity > 0 and execution == price(symbol, n), "Unexpected execution")
            signed = quantity if side == "BUY" else -quantity
            held[symbol] += signed
            costs += float(fill["transaction_cost"])
            balance -= signed * execution
        balance -= costs
        require(position["order_book_id"] == winner and held[winner] > 0, "Wrong momentum winner")
        require(
            sum(held.values()) == held[winner] == float(position["quantity"]), "Unexpected position or blocked exit"
        )
        require(math.isclose(float(account["transaction_cost"]), costs, abs_tol=1e-6), "Cost mismatch")
        market_value = held[winner] * price(winner, n)
        total = balance + market_value
        if monthly:
            require(
                abs(0.95 * total - market_value) < 100 * price(winner, n), "Monthly target differs by a lot or more"
            )
        for row in (account, portfolio):
            require(math.isclose(balance, float(row["cash"]), abs_tol=0.0001), "Cash differs from fills and fees")
            require(math.isclose(total, float(row["total_value"]), abs_tol=0.0001), "Equity mismatch")
        require(math.isclose(float(portfolio["unit_net_value"]), total / CASH, abs_tol=0.000001), "NAV mismatch")
        require(
            math.isclose(float(benchmark["unit_net_value"]), price(BENCHMARK, n) / price(BENCHMARK, series[0][0] - 1)),
            "Benchmark boundary mismatch",
        )
    require(not by_date, "Found fills outside the simulation period")
    return len(fills), total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for generated data and the report")
    parser.add_argument("--cli", default=shutil.which("investorch"), help="Installed Core executable")
    parser.add_argument("--skills", type=Path, default=SKILLS, help="Verified Skill directories to exercise")
    args = parser.parse_args()
    if not args.cli:
        parser.error("Install the reviewed InvestOrch wheel and supply --cli or put investorch on PATH")
    study = Study(args.output.parent.resolve() / args.output.name, args.cli, args.skills)
    try:
        version = study.initialize()
        service = study.call("service", "status")["service"]
        report = {
            "version": version,
            "synthetic": True,
            "portfolio": study.purchase(),
            "runs": study.compare(),
            "observation": study.observe(),
        }
        require(study.call("service", "status")["service"]["pid"] == service["pid"], "Client changed service")
    finally:
        study.stop()
    text = json.dumps(report, indent=2, allow_nan=False)
    (study.output / "report.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
