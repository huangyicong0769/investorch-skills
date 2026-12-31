"""Derive a local Codex marketplace from the checked portable collection."""

import hashlib
import json
from pathlib import PurePosixPath

MARKETPLACE = "investorch-skills"
PLUGIN = "investorch"
SELECTOR = f"{PLUGIN}@{MARKETPLACE}"
PREFIX = f"plugins/{PLUGIN}"
INDEX = ".agents/plugins/marketplace.json"
ATTRIBUTION = ("LICENSE", "NOTICE", "ORIGIN.md", "THIRD_PARTY_NOTICES.md")


def metadata(version: str) -> dict[str, bytes]:
    listing = {
        "name": MARKETPLACE,
        "interface": {"displayName": "InvestOrch Skills"},
        "plugins": [
            {
                "name": PLUGIN,
                "source": {"source": "local", "path": f"./{PREFIX}"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Productivity",
            }
        ],
    }
    interface = {
        "displayName": "InvestOrch",
        "shortDescription": "Local portfolio records and daily backtests · 本地投资组合与日线回测",
        "longDescription": (
            "Check confirmed trades, compare RQAlpha simulations and prepare observation-only Big QMT files. "
            "For portfolio records and shared backtest tasks, install InvestOrch Core 0.5.x separately. "
            "核对成交与流水、跟踪异步回测并生成大 QMT 观察脚本。仅用于研究与记账。不能下单。"
        ),
        "category": "Productivity",
        "defaultPrompt": [
            "只读查看我的投资组合。",
            "Compare two momentum windows on my synthetic data.",
            "准备一份大 QMT 观察脚本并在本地检查。",
        ],
    }
    plugin = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": PLUGIN,
        "version": version,
        "description": "InvestOrch local ledger and research workflows",
        "extensions": {"com.openai": {"interface": interface}},
    }
    return {
        key: (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
        for key, value in {INDEX: listing, f"{PREFIX}/plugin.json": plugin}.items()
    }


def files(version: str, payload: dict[str, bytes]) -> dict[str, bytes]:
    """Use the verified inventory as the only source of Skill files and notices."""
    manifest = json.loads(payload["manifest.json"])
    if manifest["version"] != version:
        raise ValueError("Collection and plugin versions must agree")
    expected = {key: manifest["resources"][key] for key in ATTRIBUTION}
    for name, spec in manifest["skills"].items():
        if spec["path"] != f"skills/{name}" or "SKILL.md" not in spec["files"]:
            raise ValueError(f"Invalid Skill path or entry point for {name}")
        for relative, checksum in spec["files"].items():
            key = f"skills/{name}/{relative}"
            path = PurePosixPath(key)
            if path.as_posix() != key or ".." in path.parts or "\\" in key or key in expected:
                raise ValueError(f"Invalid Skill member {key}")
            expected[key] = checksum
    if {key for key in payload if key.startswith("skills/")} != expected.keys() - set(ATTRIBUTION):
        raise ValueError("Skill files differ from the collection manifest")
    result = metadata(version)
    for key, checksum in expected.items():
        if key not in payload or hashlib.sha256(payload[key]).hexdigest() != checksum:
            raise ValueError(f"Missing or changed collection member {key}")
        result[f"{PREFIX}/{key}"] = payload[key]
    return result
