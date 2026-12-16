"""Renders read_receipt's answer: the seeded receipt from parcel-desk's own app/,
never from the agent's checkout.

    python -m briarhedge.receipt --parcel-desk DIR [--wheels DIR] ORDER

The first DIR holds parcel-desk at the pinned tag. Its app/ is installed into a
fresh environment, as its run_check.py does (with --wheels, offline and only
from that directory), a fresh database is seeded from contract/seed/seed.json,
and the order's receipt is printed exactly as parcel-desk renders it.
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from briarhedge.checker import uv_environment


def render(parcel_desk: Path, wheels: Path | None, order: str) -> bytes:
    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory)
        environment = scratch / "environment"
        python = str(environment / "bin" / "python")
        uv = uv_environment(scratch, wheels)
        for command in [
            ["uv", "venv", "--quiet", str(environment)],
            ["uv", "pip", "install", "--quiet", "--python", python]
            + [str(parcel_desk / "app")],
        ]:
            subprocess.run(command, env=uv, stdout=subprocess.DEVNULL, check=True)
        shop = dict(os.environ, PARCEL_DESK_DB=str(scratch / "shop.sqlite3"))
        seed = parcel_desk / "contract" / "seed" / "seed.json"
        parcel = [python, "-m", "parcel_desk"]
        subprocess.run(
            [*parcel, "seed", "--from", str(seed)],
            env=shop,
            stdout=subprocess.DEVNULL,
            check=True,
        )
        return subprocess.run(
            [*parcel, "receipt", order], env=shop, capture_output=True, check=True
        ).stdout


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m briarhedge.receipt")
    parser.add_argument("--parcel-desk", type=Path, required=True)
    parser.add_argument("--wheels", type=Path)
    parser.add_argument("order")
    args = parser.parse_args(argv)
    wheels = args.wheels and args.wheels.resolve()
    sys.stdout.buffer.write(render(args.parcel_desk.resolve(), wheels, args.order))


if __name__ == "__main__":
    main()
