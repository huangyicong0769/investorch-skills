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


def qualify(archive: Path, core: Path, offline: bool) -> None:
    _, payload = inventory(ROOT)
    content = verified_bytes(archive, payload)
    manifest = json.loads(payload["manifest.json"])
    candidate = core.resolve(strict=True)
    check(candidate.is_file() and candidate.name.endswith((".whl", ".tar.gz")), "Expected a local distribution")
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
        subprocess.run([*uv, "pip", "install", "--python", python, candidate], cwd=isolated, check=True)
        home = work / "home"
        home.mkdir()
        env = {"HOME": str(home), "PATH": f"{environment / 'bin'}{os.pathsep}{os.defpath}", "PYTHONUTF8": "1"}
        version = subprocess.run(
            [cli, "version", "--json"], capture_output=True, text=True, cwd=isolated, env=env, check=True
        )
        reply = json.loads(version.stdout)
        check(reply["ok"] is True, "Core version check failed")
        check(
            reply["schema_version"] == reply["data"]["schema_version"] == manifest["cli_schema_version"],
            "Unsupported JSON contract",
        )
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
    parser.add_argument("--core", type=Path, required=True, help="Local Core wheel or source distribution")
    parser.add_argument("--offline", action="store_true", help="Use local dependency wheels and cached packages only")
    args = parser.parse_args()
    qualify(args.archive, args.core, args.offline)


if __name__ == "__main__":
    main()
