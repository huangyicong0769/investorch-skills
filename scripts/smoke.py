"""Verify a reviewed ZIP, then run the packaged example in a fresh Core environment."""

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from core_contract import require_core
from package import ROOT, check, digest, inventory, verified_bytes


def install_core(work: Path, core: Path, offline: bool, manifest: dict) -> tuple[Path, dict[str, str]]:
    candidate = core.resolve(strict=True)
    check(candidate.is_file() and candidate.name.endswith((".whl", ".tar.gz")), "Expected a local distribution")
    isolated = work / "empty"
    isolated.mkdir()
    environment = work / "env"
    python = environment / "bin/python"
    cli = environment / "bin/investorch"
    uv = ["uv", "--offline"] if offline else ["uv"]
    subprocess.run([*uv, "venv", "--python", sys.executable, environment], cwd=isolated, check=True)
    subprocess.run([*uv, "pip", "install", "--python", python, candidate], cwd=isolated, check=True)
    home = work / "home"
    home.mkdir()
    env = {"HOME": str(home), "PATH": f"{environment / 'bin'}{os.pathsep}{os.defpath}", "PYTHONUTF8": "1"}
    version = subprocess.run(
        [cli, "version", "--json"], capture_output=True, text=True, cwd=isolated, env=env, check=True
    )
    check(manifest["cli_schema_version"] == 1, "Unsupported collection schema")
    require_core(json.loads(version.stdout), set(manifest["capabilities"]))
    return cli, env


def run_study(work: Path, cli: Path, env: dict[str, str], example: Path, skills: Path) -> dict:
    output = work / "verification"
    isolated = work / "empty"
    subprocess.run(
        [cli.with_name("python"), "-B", example, output, "--cli", cli, "--skills", skills],
        cwd=isolated,
        env=env,
        check=True,
        timeout=600,
        stdout=subprocess.DEVNULL,
    )
    check(not any(isolated.iterdir()), "Working directory polluted")
    for name in (
        "comparison.csv",
        "report.json",
        "transcript.jsonl",
        "instance/workspace/qmt-observation/qmt_observation.py",
    ):
        check((output / name).stat().st_size > 0, f"Missing study result {name}")
    report = json.loads((output / "report.json").read_bytes())
    check([run["window"] for run in report["runs"]] == [20, 60], "Incomplete comparison")
    return report


def qualify(archive: Path, core: Path, offline: bool) -> None:
    _, payload = inventory(ROOT)
    content = verified_bytes(archive, payload)
    manifest = json.loads(payload["manifest.json"])
    with tempfile.TemporaryDirectory(prefix="investorch-skills-") as tmp:
        work = Path(tmp).resolve()
        extracted = work / "collection"
        with zipfile.ZipFile(io.BytesIO(content)) as package:
            package.extractall(extracted)
        cli, env = install_core(work, core, offline, manifest)
        report = run_study(work, cli, env, extracted / "examples/offline_study.py", extracted / "skills")
        print(f"Qualified {archive.name} {digest(content)} against Core {report['version']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--core", type=Path, required=True, help="Local Core wheel or source distribution")
    parser.add_argument("--offline", action="store_true", help="Use local dependency wheels and cached packages only")
    args = parser.parse_args()
    qualify(args.archive, args.core, args.offline)


if __name__ == "__main__":
    main()
