"""Generate disposable portfolios in a new directory using an explicitly supplied CLI."""

import argparse
import json
import os
import subprocess
from pathlib import Path

from core_contract import require_core

FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures/codex"


def seed(cli: Path, output: Path, scenario: str) -> dict[str, str]:
    binary = cli.absolute()
    folder = output.absolute()
    folder.mkdir(mode=0o700)
    home = folder / "home"
    home.mkdir()
    env = {"HOME": str(home), "PATH": os.pathsep.join([str(binary.parent), os.defpath]), "PYTHONUTF8": "1"}
    root = folder / "instance"

    def run(*args, fields=None):
        cmd = [binary, *args]
        if fields is not None:
            cmd.extend(["--input", "-"])
        if args != ("version",):
            cmd.extend(["--root", root])
        result = subprocess.run(
            [*cmd, "--json"],
            input=json.dumps(fields) if fields is not None else "",
            text=True,
            cwd=folder,
            env=env,
            timeout=60,
            capture_output=True,
            check=True,
        )
        return json.loads(result.stdout)

    require_core(run("version"), {"config", "portfolio", "service"})
    items = json.loads((FIXTURES / "portfolios.json").read_text(encoding="utf-8"))[scenario]
    run("init")
    try:
        return populate(run, items)
    finally:
        if run("service", "status")["data"]["state"] != "stopped":
            run("service", "stop", "--wait")


def populate(run, items: list[dict]) -> dict[str, str]:
    identifiers = {}
    for item in items:
        options = ["--name", item["name"], "--base-currency", "CNY"]
        if "description" in item:
            options.extend(["--description", item["description"]])
        portfolio = run("portfolio", "create", *options)["data"]["portfolio"]
        pid = portfolio["portfolio_id"]
        identifiers[item["key"]] = pid
        if "cash" in item:
            run(
                "portfolio",
                "initialize",
                pid,
                fields={"cash": item["cash"], "effective_at": "2025-01-01T09:00:00+08:00"},
            )
        for day, amount in enumerate(item.get("flows", []), start=2):
            run(
                "portfolio",
                "cash-flow",
                pid,
                fields={"amount": amount, "effective_at": f"2025-01-{day:02}T09:00:00+08:00"},
            )
        if item.get("archive"):
            run("portfolio", "archive", pid)

    discovered = run("portfolio", "list", "--include-archived")["data"]["portfolios"]
    if len(discovered) != len(items) or {p["portfolio_id"] for p in discovered} != set(identifiers.values()):
        raise ValueError("Seeded portfolio identities did not round-trip")
    return identifiers


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory. Its instance/ child holds the synthetic data.")
    parser.add_argument("--cli", type=Path, required=True, help="Path to a trusted Core executable")
    parser.add_argument("--scenario", choices=("primary", "ambiguous"), default="primary")
    options = parser.parse_args()
    print(json.dumps(seed(options.cli, options.output, options.scenario), indent=2))


if __name__ == "__main__":
    main()
