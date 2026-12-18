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

from package import ROOT, check, digest, inventory, verified_bytes


def qualify(archive: Path, core: str, offline: bool) -> None:
    _, payload = inventory(ROOT)
    content = verified_bytes(archive, payload)
    manifest = json.loads(payload["manifest.json"])
    if core == "minimum":
        distribution = f"investorch=={manifest['tested_core']}"
    elif core == "latest":
        distribution = "investorch" + manifest["core"]
    else:
        candidate = Path(core).resolve(strict=True)
        check(candidate.is_file() and candidate.name.endswith((".whl", ".tar.gz")), "Expected a local distribution")
        distribution = str(candidate)

    with tempfile.TemporaryDirectory(prefix="investorch-skills-") as tmp:
        work = Path(tmp).resolve()
        extracted = work / "collection"
        with zipfile.ZipFile(io.BytesIO(content)) as package:
            package.extractall(extracted)
        isolated = work / "empty"
        isolated.mkdir()
        environment = work / "env"
        python = environment / "bin/python"
        cli = environment / "bin/investorch"
        uv = ["uv", "--offline"] if offline else ["uv"]
        subprocess.run([*uv, "venv", "--python", sys.executable, environment], cwd=isolated, check=True)
        subprocess.run([*uv, "pip", "install", "--python", python, distribution], cwd=isolated, check=True)
        home = work / "home"
        home.mkdir()
        env = {"HOME": str(home), "PATH": f"{environment / 'bin'}{os.pathsep}{os.defpath}", "PYTHONUTF8": "1"}
        subprocess.run(
            [
                python,
                "-I",
                "-c",
                "import importlib.util as u,sys; sys.exit(u.find_spec('investorch_harness') is not None)",
            ],
            cwd=isolated,
            env=env,
            check=True,
        )
        version = subprocess.run(
            [cli, "version", "--json"], capture_output=True, text=True, cwd=isolated, env=env, check=True
        )
        reply = json.loads(version.stdout)
        check(reply["ok"] is True, "Core version check failed")
        check(
            reply["schema_version"] == reply["data"]["schema_version"] == manifest["cli_schema_version"],
            "Unsupported JSON contract",
        )
        check(reply["data"]["portfolio_schema_version"] == manifest["portfolio_schema_version"], "Unsupported schema")
        missing = set(manifest["capabilities"]).difference(reply["data"]["capabilities"])
        check(not missing, f"Missing Core capabilities: {sorted(missing)}")
        output = work / "verification"
        subprocess.run(
            [python, "-B", extracted / "examples/offline_study.py", output, "--cli", cli],
            cwd=isolated,
            env=env,
            check=True,
            timeout=600,
        )
        check(not any(isolated.iterdir()), "Working directory polluted")
        print(f"Qualified {archive.name} {digest(content)} against Core {reply['data']['version']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--core", required=True, help="minimum, latest or an absolute candidate wheel/sdist path")
    parser.add_argument("--offline", action="store_true", help="Use local dependency wheels and cached packages only")
    args = parser.parse_args()
    qualify(args.archive, args.core, args.offline)


if __name__ == "__main__":
    main()
