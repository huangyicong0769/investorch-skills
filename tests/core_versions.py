"""Sample versions from the Core interval shipped in the Skills manifest."""

from packaging.specifiers import SpecifierSet
from packaging.version import Version

from scripts.core_contract import CORE

SUPPORTED = SpecifierSet(CORE)
_bounds = {spec.operator: Version(spec.version) for spec in SUPPORTED}
_lower = _bounds[">="]
MINIMUM = str(_lower)
NEXT_PATCH = f"{_lower.major}.{_lower.minor}.{_lower.micro + 1}"


def stable_versions() -> list[str]:
    """Probe both boundaries and the preceding series, including multi-digit patches."""
    versions = set()
    for bound in _bounds.values():
        major, minor, patch = bound.major, bound.minor, bound.micro
        for candidate in (patch - 1, patch, patch + 1, patch + 2, patch + 123):
            if candidate >= 0:
                versions.add(f"{major}.{minor}.{candidate}")
        if minor:
            versions.update((f"{major}.{minor - 1}.0", f"{major}.{minor - 1}.1"))
        if major:
            versions.add(f"{major - 1}.{minor}.{patch}")
        versions.add(f"{major + 1}.{minor}.{patch}")
    return sorted(versions, key=Version)
