"""Briarhedge's command line: one subcommand per role."""

import argparse
import os
import sys
import tomllib
from pathlib import Path

import anyio
import httpx
import uvicorn
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine

from briarhedge import calls, decision_log, gateway, review, runner
from briarhedge.config import load

# Each service's port; Compose publishes the gateway's and the review service's.
SERVICES = {"gateway": 8400, "review": 8401, "checker-runner": 8402}
# What the gateway and the review service read from their environment.
ENVIRONMENT = {
    "gateway": ["BRIARHEDGE_DATABASE_URL", "BRIARHEDGE_OPA_URL"],
    "review": ["BRIARHEDGE_DATABASE_URL"],
}
COMMANDS = {
    "replay": "compare two policy bundles over the corpus",
    "export": "export governance cases from committed rows",
}
LOG = "write the decision log, as JSON Lines, from committed rows"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="briarhedge", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, port in SERVICES.items():
        service = commands.add_parser(name, help=f"run the {name} service on {port}")
        service.add_argument(
            "--host",
            default="127.0.0.1",
            help="address to listen on (default: %(default)s)",
        )
        if name in ENVIRONMENT:
            service.add_argument(
                "--config", type=Path, required=True, help="reviewed configuration"
            )
    for name, help in COMMANDS.items():
        commands.add_parser(name, help=help)
    log = commands.add_parser("decision-log", help=LOG)
    log.add_argument(
        "--output", type=Path, help="file to write (default: standard output)"
    )
    args = parser.parse_args(argv)

    if args.command in ENVIRONMENT:
        try:
            config = load(args.config)
        except (OSError, tomllib.TOMLDecodeError, ValidationError) as error:
            sys.exit(f"briarhedge {args.command}: {args.config}: {error}")
        needed = ENVIRONMENT[args.command]
        missing = [name for name in needed if not os.environ.get(name)]
        if missing:
            sys.exit(f"briarhedge {args.command}: set {', '.join(missing)}")
        url = os.environ["BRIARHEDGE_DATABASE_URL"]
        if args.command == "gateway":
            opa = httpx.AsyncClient(base_url=os.environ["BRIARHEDGE_OPA_URL"])
            services = calls.Services(
                config, calls.database(url), opa, httpx.AsyncClient()
            )
            served = gateway.app(services)
        else:
            served = review.app(config, review.database(url))
        uvicorn.run(served, host=args.host, port=SERVICES[args.command])
    elif args.command == "decision-log":
        if not os.environ.get("BRIARHEDGE_DATABASE_URL"):
            sys.exit("briarhedge decision-log: set BRIARHEDGE_DATABASE_URL")
        engine = calls.database(os.environ["BRIARHEDGE_DATABASE_URL"])
        anyio.run(_log, engine, args.output)
    elif args.command == "checker-runner":
        port = SERVICES["checker-runner"]
        uvicorn.run(runner.app(), host=args.host, port=port, lifespan="off")
    else:
        sys.exit(f"briarhedge {args.command}: not built yet")


async def _log(engine: AsyncEngine, output: Path | None) -> None:
    try:
        if output is None:
            await decision_log.write(engine, sys.stdout)
        else:
            with output.open("w") as file:
                await decision_log.write(engine, file)
    finally:
        await engine.dispose()
