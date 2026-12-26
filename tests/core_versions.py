"""Sample versions from the Core interval shipped in the Skills manifest."""

from scripts.core_contract import CORE

_lower, _upper = CORE.split(",")
MINIMUM = _lower.removeprefix(">=")
_series, _patch = MINIMUM.rsplit(".", 1)
NEXT_PATCH = f"{_series}.{int(_patch) + 1}"


def outside_interval():
    upper = _upper.removeprefix("<")
    yield upper + ".0" * (2 - upper.count("."))
    parts = MINIMUM.split(".")
    for index, number in enumerate(parts):
        if int(number):
            earlier = parts.copy()
            earlier[index] = str(int(number) - 1)
            yield ".".join(earlier)
