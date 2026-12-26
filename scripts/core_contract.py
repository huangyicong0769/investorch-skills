"""Check the public Core contract before a maintainer starts a synthetic run."""

import re

CORE = ">=0.5.0,<0.6"
CAPABILITIES = ("portfolio", "backtest", "config", "backup", "migrate", "doctor", "service", "backtest_tasks")


def require_core(reply: dict, capabilities: set[str]) -> str:
    if not isinstance(reply, dict) or reply.get("ok") is not True or not isinstance(reply.get("data"), dict):
        raise ValueError("Expected a successful Core version response")
    data = reply["data"]
    for obj in (reply, data):
        schema = obj.get("schema_version")
        if type(schema) is not int or schema != 1:
            raise ValueError("Expected JSON schema 1 on the envelope and data")
    version = data.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"0\.5\.(?:0|[1-9][0-9]*)", version):
        raise ValueError(f"Expected stable InvestOrch Core {CORE}")
    reported = data.get("capabilities")
    if not isinstance(reported, list) or not all(isinstance(name, str) for name in reported):
        raise ValueError("Expected a list of capabilities")
    missing = capabilities.difference(reported)
    if missing:
        raise ValueError(f"Missing Core capabilities: {sorted(missing)}")
    return version
