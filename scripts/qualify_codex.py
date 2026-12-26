"""Optional release check with an installed plugin, a local Core distribution and synthetic data."""

import argparse
import io
import json
import subprocess
import tempfile
import zipfile
from decimal import Decimal
from pathlib import Path

import codex_package as codex
from package import ROOT, check, digest, inventory, verified_bytes
from smoke import install_core, run_study
from smoke_codex import LocalClient, tree


class Instance:
    def __init__(self, work: Path, cli: Path, env: dict[str, str]):
        self.cwd = work / "empty"
        self.cli = cli
        self.env = env
        self.root = work / "verification/instance"
        self.commands = set()
        self.rejections = set()

    def call(self, *args: str, fields=None, rejected=False, root: Path | None = None):
        cmd = [self.cli, *args, "--root", root or self.root, "--json"]
        if fields is not None:
            cmd.extend(("--input", "-"))
        reply = subprocess.run(
            cmd,
            cwd=self.cwd,
            env=self.env,
            input=json.dumps(fields) if fields is not None else "",
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        response = json.loads(reply.stdout)
        check(
            type(response.get("schema_version")) is int and response["schema_version"] == 1, "Invalid response schema"
        )
        if rejected:
            check(reply.returncode in (2, 3, 4, 5) and response["ok"] is False, f"Expected rejection of {args[:2]}")
            return response["error"]
        code = response.get("error", {}).get("code")
        check(reply.returncode == 0 and response["ok"] is True, f"Failed {args[:2]} ({code})")
        return response["data"]

    def stop(self, root: Path | None = None) -> None:
        if self.call("service", "status", root=root)["state"] != "stopped":
            self.call("service", "stop", "--wait", root=root)
            check(self.call("service", "status", root=root)["state"] == "stopped", "Service did not stop")

    def business_files(self) -> dict[str, bytes]:
        # Request logs and endpoint metadata are independent of ledger and artifact changes.
        return tree(self.root, exclude_top=".investorch-service")

    def portfolio(self, action, *args, fields=None):
        result = self.call("portfolio", action, *args, fields=fields)
        self.commands.add(action)
        return result

    def reject(self, action, *args, fields=None):
        before = self.business_files()
        reason = self.call("portfolio", action, *args, fields=fields, rejected=True)
        check(reason["code"] and self.business_files() == before, f"Rejected {action} changed the instance")
        self.rejections.add(action)

    def post(self, action, *ids, **fields):
        before = {pid: self.portfolio("ledger", pid)["entries"] for pid in ids}
        result = self.portfolio(action, *ids, fields=fields)
        check(set(result["states"]) == set(ids) and result["operation_id"], "Incorrect receipt targets")
        check(len(result["entries"]) == (2 if action == "correct" else len(ids)), "Unexpected receipt size")
        for pid in ids:
            state = self.portfolio("show", pid)["state"]
            ledger = self.portfolio("ledger", pid)
            check(not ledger["has_older"] and state == result["states"][pid], "Receipt state differs")
            history = ledger["entries"]
            offset = len(before[pid])
            check(history[:offset] == before[pid], "Prior history changed")
            entries = history[offset:]
            check(all(e["operation_id"] == result["operation_id"] for e in entries), "Wrong operation")
            receipt = [e for e in result["entries"] if e["portfolio_id"] == pid]
            check(len(entries) == len(receipt) == (2 if action == "correct" else 1), "Incorrect entry count")
            for entry, brief in zip(entries, receipt, strict=True):
                check(entry["entry_id"] == brief["entry_id"] and entry["sequence"] == brief["sequence"], "Wrong entry")
            if len(ids) == 2:
                payload = entries[0]["payload"]
                check(payload["direction"] == ("OUT" if pid == ids[0] else "IN"), "Wrong transfer direction")
                if action == "transfer-cash":
                    check(
                        payload["currency"] == "CNY" and Decimal(payload["amount"]) == 100, "Wrong currency or amount"
                    )
                elif action == "transfer-position":
                    check(
                        Decimal(payload["quantity"]) == 20 and Decimal(payload["transferred_cost"]) == 200,
                        "Wrong derived transfer cost",
                    )
        return result["entries"]


def check_portfolios(app: Instance, study: dict) -> None:
    p = study["portfolio"]["state"]["portfolio_id"]
    transcript = (app.root.parent / "transcript.jsonl").read_text(encoding="utf-8")
    for event in map(json.loads, transcript.splitlines()):
        if event["exit"] == 0 and event["argv"][1] == "portfolio":
            app.commands.add(event["argv"][2])
    page = app.portfolio("ledger", p, "--limit", "1")
    check(page["has_older"] and page["entries"][0]["entry_id"] == study["portfolio"]["entry_id"], "Wrong trade")
    app.reject("trade", p, fields={"code": "600000", "quantity": "100"})
    app.reject("create", "--name", "", "--base-currency", "CNY")
    q = app.portfolio("create", "--name", "Reserve", "--base-currency", "CNY")["portfolio"]["portfolio_id"]
    app.post("initialize", q, cash="500.00")
    app.reject("initialize", q, fields={"cash": "1"})
    app.reject("update", q, "--name", "")
    app.portfolio("update", q, "--description", "Synthetic reserve")
    check(app.portfolio("show", q)["portfolio"]["description"] == "Synthetic reserve", "Wrong metadata")

    (flow,) = app.post("cash-flow", p, amount="1.25")
    app.reject("cash-flow", p, fields={"amount": 1.25})
    void, replacement = app.post(
        "correct",
        p,
        target_entry_id=flow["entry_id"],
        reason="Correct deposit",
        replacement={"type": "cash_flow", "amount": "1.75"},
    )
    entries = app.portfolio("ledger", p)["entries"]
    check(
        [e["entry_id"] for e in entries[-3:]] == [flow["entry_id"], void["entry_id"], replacement["entry_id"]],
        "Correction lost its target",
    )
    check(
        entries[-2]["entry_type"] == "VOID" and entries[-2]["payload"]["target_entry_id"] == flow["entry_id"],
        "Incorrect VOID",
    )
    app.post("income", p, gross_amount="5", tax="1", other_fee="0")
    app.reject("income", p, fields={"gross_amount": "5"})
    check(Decimal(app.portfolio("show", p)["state"]["cash"]["CNY"]) == Decimal("9000.75"), "Wrong income")
    instrument = {"code": "600000", "market": "XSHG"}
    app.post(
        "adjust-position", p, **instrument, resulting_quantity="120", resulting_total_cost="1200", reason="Balance"
    )
    app.reject("adjust-position", p, fields=instrument)
    app.post("adjust-cash", p, resulting_amount="9100", reason="Balance")
    app.reject("adjust-cash", p, fields={"resulting_amount": "1"})
    app.reject(
        "correct",
        p,
        fields={
            "target_entry_id": flow["entry_id"],
            "reason": "",
            "replacement": {"type": "cash_flow", "amount": "90"},
        },
    )
    app.post("transfer-cash", p, q, amount="100")
    app.reject("transfer-cash", p, p, fields={"amount": "100"})
    app.reject("transfer-position", p, q, fields=instrument | {"quantity": "20", "transferred_cost": "1"})
    app.post("transfer-position", p, q, **instrument, quantity="20")
    app.reject("transfer-position", p, q, fields=instrument | {"quantity": "9999"})
    for pid, cash, shares, cost in ((p, 9000, 100, 1000), (q, 600, 20, 200)):
        state = app.portfolio("show", pid)["state"]
        (holding,) = state["holdings"]
        check(Decimal(state["cash"]["CNY"]) == cash and holding["instrument"] == instrument, "Incorrect transfer")
        check(Decimal(holding["quantity"]) == shares and Decimal(holding["total_cost"]) == cost, "Wrong basis")

    app.portfolio("archive", q)
    app.reject("archive", q)
    app.reject("cash-flow", q, fields={"amount": "1"})
    check(not app.portfolio("list", "--query", "Reserve")["portfolios"], "Archived item is active")
    (match,) = app.portfolio("list", "--include-archived", "--query", "Reserve")["portfolios"]
    check(match["portfolio_id"] == q and match["status"] == "ARCHIVED", "Archived identity lost")
    app.portfolio("restore", q)
    app.reject("restore", q)
    check(app.portfolio("show", q)["portfolio"]["status"] == "ACTIVE", "Restore did not persist")
    check(len(app.commands) == 16 and app.rejections == app.commands - {"list", "show", "ledger"}, "Missing case")


def check_failure_paths(app: Instance) -> None:
    config = app.call("config", "show")
    workspace = Path(config["workspace_dir"])
    check(workspace.resolve().is_relative_to(app.root), "Unexpected synthetic workspace")
    options = ("--start", "2025-01-06", "--end", "2025-01-10", "--initial-cash", "100000")
    absent = app.call("backtest", "run", "absent.py", *options, rejected=True)
    check(absent["code"] == "STRATEGY_NOT_FOUND" and not absent["details"].get("run_id"), "Unexpected allocation")
    source = workspace / "failure.py"
    with source.open("x", encoding="utf-8") as stream:
        stream.write("def init(context):\n    raise ValueError('Synthetic failure')\n")
    # Temporarily set aside only the fixture produced by this run.
    bundle = Path(config["rqalpha_bundle_dir"])
    check(bundle.resolve().is_relative_to(app.root), "Unexpected study bundle")
    parked = bundle.rename(app.root / "held-bundle")
    try:
        missing = app.call("backtest", "run", "momentum-example/momentum20.py", *options, rejected=True)
        check(missing["code"] == "BACKTEST_DATA_MISSING", "Unexpected missing-data error")
        if run_id := missing["details"].get("run_id"):
            diagnostics = app.call("backtest", "show", run_id)["diagnostics"]
            check(diagnostics["status"] == "failed", "Missing data failure evidence")
    finally:
        parked.rename(bundle)
    rqalpha = Path(app.env["HOME"]) / ".rqalpha"
    rqalpha.mkdir(exist_ok=True)
    (rqalpha / "config.yml").write_text("base:\n  rqdatac_uri: disabled\n", encoding="utf-8")
    overrides = app.root.parent / "zero-rate.json"
    overrides.write_text('{"stock_commission_multiplier": 0}', encoding="utf-8")
    error = app.call(
        "backtest", "run", "momentum-example/momentum20.py", *options, "--parameters", str(overrides), rejected=True
    )
    check(error["code"] == "BACKTEST_FAILED" and "min_commission must be 0" in error["message"], "Missing engine cause")
    rejected = app.call("backtest", "show", error["details"]["run_id"])
    check(
        rejected["diagnostics"]["status"] == "failed" and rejected["engine_runtime"] is None,
        "Unexpected startup observation",
    )
    failed = app.call("backtest", "run", source.name, *options, rejected=True)
    saved = app.call("backtest", "show", failed["details"]["run_id"])
    check(saved["diagnostics"]["status"] == "failed", "Missing failed run diagnostics")
    check(app.call("config", "show") == config, "Study changed the configuration")


def check_cancellation(app: Instance) -> None:
    workspace = Path(app.call("config", "show")["workspace_dir"])
    check(workspace.resolve().is_relative_to(app.root), "Unexpected synthetic workspace")
    source = workspace / "cancel.py"
    with source.open("x", encoding="utf-8") as stream:
        stream.write("import time\n\ndef init(context):\n    time.sleep(30)\n")
    job = app.call("backtest", "run", source.name, "--start", "2025-01-06", "--end", "2025-01-10", "--detach")
    run_id = job["run_id"]
    check(app.call("backtest", "status", run_id)["status"] in ("RUNNING", "QUEUED"), "Task finished early")
    check(app.call("backtest", "cancel", run_id)["status"] == "CANCELLED", "Cancellation failed")
    check(app.call("backtest", "status", run_id)["status"] == "CANCELLED", "Cancellation was lost")


def check_maintenance(app: Instance, pid: str) -> None:
    def report(*args, allowed=(0,)):
        result = subprocess.run(
            [app.cli, *args],
            env=app.env,
            cwd=app.cwd,
            capture_output=True,
            timeout=90,
            check=False,
        )
        check(result.returncode in allowed, "Unexpected management exit")
        data = json.loads(result.stdout)
        if "exit_code" in data:
            check(data["exit_code"] == result.returncode, "Reported and actual exit codes differ")
        return data

    original = app.portfolio("ledger", pid)
    check(app.call("service", "status")["state"] == "running", "Expected a live service before backup")
    archive, restored = app.cwd / "business.zip", app.cwd / "restored"
    create = ("backup", "create", "--root", app.root, "--output", archive, "--json")
    failure = report(*create, allowed=(1,))
    check(failure["ok"] is False and not archive.exists(), "Backup bypassed service lock")
    error = failure["error"]
    message = error["message"].casefold()
    busy = "instance" in message and "in use" in message
    check(
        error["code"] == "BACKUP_FAILED" and (busy or "stop the service" in message),
        f"Expected a service lock rejection, got {error['message']}",
    )
    app.stop()
    before = app.business_files()
    for args in (("doctor",), ("upgrade", "check")):
        data = report(*args, "--root", app.root, "--json", allowed=(0, 1))
        check(data["scope"] == "core" and data["checks"] and data["exit_code"] in (0, 1), "Invalid diagnostic")
    preview = report("migrate", "portfolio", "--root", app.root, "--dry-run")
    check(preview["safe"] and app.business_files() == before, "Migration preview failed")
    created = report(*create)
    verified = report("backup", "verify", archive)
    recovered = report("backup", "restore", archive, "--destination", restored)
    check(verified["verified"] and recovered["restored"], "Backup round-trip failed")
    manifest = created["manifest"]
    check(manifest["scope"] == "core" and manifest == verified["manifest"] == recovered["manifest"], "Wrong backup")
    with zipfile.ZipFile(archive) as package:
        check(all(".investorch-service" not in Path(p).parts for p in package.namelist()), "Runtime in backup")
    check(app.call("service", "status")["state"] == "stopped", "Maintenance restarted the original service")
    check(app.call("service", "status", root=restored)["state"] == "stopped", "Restore started a service")
    try:
        ledger = app.call("portfolio", "ledger", pid, root=restored)
        check(ledger == original and app.business_files() == before, "Recovery changed history")
    finally:
        app.stop(restored)


def qualify(archive: Path, binary: Path, core: Path, offline: bool) -> dict:
    version, payload = inventory(ROOT)
    files = codex.files(version, payload)
    content = verified_bytes(archive, files)
    prefix = codex.PREFIX + "/"
    expected = {k.removeprefix(prefix): data for k, data in files.items() if k.startswith(prefix)}
    with tempfile.TemporaryDirectory(prefix="investorch-check-") as tmp:
        work = Path(tmp).resolve()
        cli, env = install_core(work, core, offline, json.loads(payload["manifest.json"]))
        client = LocalClient(binary, work / "client")
        with zipfile.ZipFile(io.BytesIO(content)) as marketplace:
            marketplace.extractall(client.source)
        client.install(client.source)
        root = client.inspect(expected)
        study = run_study(work, cli, env, ROOT / "examples/offline_study.py", root / "skills")
        app = Instance(work, cli, env)
        try:
            check_portfolios(app, study)
            check_failure_paths(app)
            check_cancellation(app)
            check(tree(root) == expected, "Study modified installed files")
            pid = study["portfolio"]["state"]["portfolio_id"]
            check_maintenance(app, pid)
            ledger = app.portfolio("ledger", pid)
            service_pid = app.call("service", "status")["service"]["pid"]
            before = app.business_files()
            client.remove()
            check(app.call("service", "status")["service"]["pid"] == service_pid, "Uninstall stopped the service")
            check(app.business_files() == before and ledger == app.portfolio("ledger", pid), "Uninstall changed data")
        finally:
            app.stop()
        return {
            "status": "passed",
            "client": client.command("--version").strip(),
            "core": study["version"],
            "sha256": digest(content),
            "commands": sorted(app.commands),
            "rejected": sorted(app.rejections),
            "runs": [{"window": run["window"], "fills": run["fills"]} for run in study["runs"]],
            "observation": study["observation"],
            "failure_cases": ["missing_source", "missing_bundle", "commission_profile", "strategy_exception"],
            "detached_cancellation": True,
            "live_backup_refused": True,
            "backup_recovered": True,
            "uninstall_preserved_service": True,
            "uninstall_preserved_instance": True,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--codex", type=Path, required=True)
    parser.add_argument("--core", type=Path, required=True, help="Trusted local Core wheel or source distribution")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    print(json.dumps(qualify(args.archive, args.codex, args.core, args.offline), indent=2))


if __name__ == "__main__":
    main()
