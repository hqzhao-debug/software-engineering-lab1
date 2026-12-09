"""Fuzz the local project's integer-to-currency formatter using synthetic cents."""

import importlib
import os
import sys
from pathlib import Path

import atheris

project = Path(os.environ["LAB4_PROJECT"]).resolve()
if not (project / "campus_market" / "models.py").is_file():
    raise SystemExit(f"No campus_market/models.py under {project}")
sys.path.insert(0, str(project))
module = importlib.import_module("campus_market.models")
assert Path(module.__file__).resolve() == project / "campus_market" / "models.py"
format_money = atheris.instrument_func(module.format_money)
executions = 0


@atheris.instrument_func
def check_amount(data):
    """Treat one to three bytes as a nonnegative big-endian amount in cents."""
    global executions
    executions += 1
    if not 1 <= len(data) <= 3:
        return
    cents = int.from_bytes(data, "big")
    whole, fraction = divmod(cents, 100)
    expected = f"{whole}.{fraction:02d}"
    try:
        observed = format_money(cents)
        if observed != expected:
            raise AssertionError(f"got {observed!r}, expected {expected!r}")
    except Exception:
        print(
            f"target_call={executions} input_hex={data.hex()} "
            f"cents={cents} expected={expected!r}",
            flush=True,
        )
        raise


if __name__ == "__main__":
    print(f"target={module.__file__}", flush=True)
    atheris.Setup(sys.argv, check_amount)
    atheris.Fuzz()
