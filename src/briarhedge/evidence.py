"""The gateway's side of the checker runner: ask the environment's runner to run
its checker, and read the answer (AGENTS.md invariant 2). Every call asks
afresh; nothing is cached.

No answer (the runner cannot be reached, or the check timed out, crashed or
printed too much) raises Unavailable. An answer that is not checker_response/v1,
or whose patch digest is not the SHA-256 of its patch, raises Malformed. Both
block the action.
"""

import hashlib

import httpx

from briarhedge.config import Environment
from briarhedge.messages import CheckerResponse, Malformed, read_checker_response

# Time the runner may take beyond the check's own timeout.
MARGIN = 10.0


class Unavailable(Exception):
    """The checker gave no answer."""


async def check(client: httpx.AsyncClient, environment: Environment) -> CheckerResponse:
    run = {
        "checkout": environment.checkout,
        "command": environment.checker,
        "variables": environment.variables,
        "timeout": environment.timeout,
    }
    try:
        response = await client.post(
            f"{environment.runner}/run", json=run, timeout=environment.timeout + MARGIN
        )
    except httpx.HTTPError as error:
        raise Unavailable(
            f"checker runner unreachable: {type(error).__name__}"
        ) from None
    if response.status_code != 200:
        raise Unavailable(f"checker runner answered {response.status_code}")
    answer = read_checker_response(response.content)
    recomputed = "sha256:" + hashlib.sha256(answer.patch.encode()).hexdigest()
    if answer.patch_digest != recomputed:
        raise Malformed("patch_digest is not the SHA-256 of the patch")
    return answer
