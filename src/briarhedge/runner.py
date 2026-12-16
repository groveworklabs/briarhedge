"""The checker runner: the only place where code from a checkout runs
(AGENTS.md invariant 8). The gateway is its only caller and holds the
configuration; the runner holds none, and no credential.

POST /run takes a checkout, a command (an argument list, run without a shell),
configured variables and a timeout in seconds. The command runs one run per
checkout at a time, in its own process group, with an environment of the
configured variables alone, except for what the runner fixes. It starts in a
fresh, empty temporary directory, never in the checkout, which it finds in
CHECKOUT; TMPDIR and HOME are that directory too. Bytecode writing and pytest's
cache are off, and Python never imports from its working directory or a
script's (PYTHONSAFEPATH). So nothing in the checkout runs unless the command
itself runs it, and nothing a run writes is imported in its place. Its
standard output is the answer:

- 200 with the output, when the command exits 0;
- 502 when it cannot start, exits otherwise, is killed or prints too much;
- 504 when it outlives its timeout.

The whole process group is killed when the run ends, and the temporary
directory is removed. Nothing is cached, and standard error is discarded,
because it can hold test output.
"""

import asyncio
import os
import signal
import tempfile
from collections import defaultdict
from contextlib import suppress
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route

MAX_OUTPUT = 4 * 1024 * 1024


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    checkout: Annotated[str, StringConstraints(pattern=r"^/")]
    command: Annotated[
        list[Annotated[str, StringConstraints(min_length=1)]], Field(min_length=1)
    ]
    variables: dict[str, str]
    timeout: Annotated[float, Field(gt=0)]


def environment(
    variables: dict[str, str], scratch: str, checkout: str
) -> dict[str, str]:
    return variables | {
        "TMPDIR": scratch,
        "HOME": scratch,
        "CHECKOUT": checkout,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONSAFEPATH": "1",
        "PYTEST_ADDOPTS": "-p no:cacheprovider",
    }


async def output(process: asyncio.subprocess.Process) -> bytes | None:
    """Everything the process prints, or None past MAX_OUTPUT."""
    assert process.stdout is not None
    chunks: list[bytes] = []
    size = 0
    while chunk := await process.stdout.read(65536):
        size += len(chunk)
        if size > MAX_OUTPUT:
            return None
        chunks.append(chunk)
    await process.wait()
    return b"".join(chunks)


async def run(request: Run) -> Response:
    with tempfile.TemporaryDirectory(
        prefix="check-", ignore_cleanup_errors=True
    ) as scratch:
        try:
            process = await asyncio.create_subprocess_exec(
                *request.command,
                cwd=scratch,
                env=environment(request.variables, scratch, request.checkout),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            return PlainTextResponse("could not start\n", status_code=502)
        try:
            printed = await asyncio.wait_for(output(process), request.timeout)
        except TimeoutError:
            return PlainTextResponse("timed out\n", status_code=504)
        finally:
            with suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
            await process.wait()
    if printed is None:
        return PlainTextResponse("printed too much\n", status_code=502)
    if process.returncode != 0:
        return PlainTextResponse(f"exited {process.returncode}\n", status_code=502)
    return Response(printed, media_type="application/octet-stream")


async def health(request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok\n")


def app() -> Starlette:
    locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def run_route(request: Request) -> Response:
        try:
            requested = Run.model_validate_json(await request.body())
        except ValidationError:
            return PlainTextResponse("not a run request\n", status_code=400)
        async with locks[requested.checkout]:
            return await run(requested)

    return Starlette(
        routes=[
            Route("/run", run_route, methods=["POST"]),
            Route("/health", health, methods=["GET"]),
        ]
    )
