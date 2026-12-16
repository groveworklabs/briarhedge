"""Briarhedge's command line: one subcommand per role."""

import argparse
import os
import sys
import tomllib
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from pydantic import ValidationError

from briarhedge import calls, gateway, runner
from briarhedge.config import load

# Each service's port; Compose publishes the gateway's and the review service's.
SERVICES = {"gateway": 8400, "review": 8401, "checker-runner": 8402}
# Where the gateway finds PostgreSQL and OPA.
GATEWAY_ENVIRONMENT = ["BRIARHEDGE_DATABASE_URL", "BRIARHEDGE_OPA_URL"]
COMMANDS = {
    "replay": "compare two policy bundles over the corpus",
    "export": "export governance cases from committed rows",
}


async def health_only(
    scope: dict[str, Any],
    receive: Callable[[], Awaitable[dict[str, Any]]],
    send: Callable[[dict[str, Any]], Awaitable[None]],
) -> None:
    """Answer GET /health with 200 and every other path with 404."""
    found = scope["path"] == "/health"
    await send(
        {
            "type": "http.response.start",
            "status": 200 if found else 404,
            "headers": [(b"content-type", b"text/plain; charset=utf-8")],
        }
    )
    await send({"type": "http.response.body", "body": b"ok\n" if found else b""})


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
        if name == "gateway":
            service.add_argument(
                "--config", type=Path, required=True, help="reviewed configuration"
            )
    for name, help in COMMANDS.items():
        commands.add_parser(name, help=help)
    args = parser.parse_args(argv)

    if args.command == "gateway":
        try:
            config = load(args.config)
        except (OSError, tomllib.TOMLDecodeError, ValidationError) as error:
            sys.exit(f"briarhedge gateway: {args.config}: {error}")
        missing = [name for name in GATEWAY_ENVIRONMENT if not os.environ.get(name)]
        if missing:
            sys.exit(f"briarhedge gateway: set {', '.join(missing)}")
        services = calls.Services(
            config,
            calls.database(os.environ["BRIARHEDGE_DATABASE_URL"]),
            httpx.AsyncClient(base_url=os.environ["BRIARHEDGE_OPA_URL"]),
            httpx.AsyncClient(),
        )
        uvicorn.run(gateway.app(services), host=args.host, port=SERVICES["gateway"])
    elif args.command == "checker-runner":
        port = SERVICES["checker-runner"]
        uvicorn.run(runner.app(), host=args.host, port=port, lifespan="off")
    elif args.command in SERVICES:
        # shortcut: a service answers only /health until its sub-issue builds it.
        uvicorn.run(
            health_only, host=args.host, port=SERVICES[args.command], lifespan="off"
        )
    else:
        sys.exit(f"briarhedge {args.command}: not built yet")
