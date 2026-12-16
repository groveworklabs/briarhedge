"""Asks OPA for a decision. Any answer that is not one blocks the call as an
operational error, never as a decision (AGENTS.md invariant 1).

OPA leaves failing closed to its caller: an undefined decision is a 200 with no
result. So every answer is checked here, and nothing is cached.
"""

import re
from dataclasses import dataclass
from typing import Any

import httpx

PATH = "/v1/data/briarhedge/decision"
OUTCOMES = frozenset({"allow", "deny", "review"})
TIMEOUT = httpx.Timeout(5.0)
# The policy revisions every record and the decision log can carry.
REVISION = r"^[A-Za-z0-9._-]+$"


class PolicyError(Exception):
    """OPA gave no decision; the call is blocked and the error recorded."""


@dataclass(frozen=True)
class Decision:
    outcome: str
    reason: str
    policy_revision: str


async def decide(client: httpx.AsyncClient, policy_input: dict[str, Any]) -> Decision:
    """Ask OPA at the client's base URL, and record the bundle revision it reports."""
    try:
        response = await client.post(
            PATH,
            params={"provenance": "true"},
            json={"input": policy_input},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError as error:
        raise PolicyError(f"OPA did not answer: {error!r}") from error
    if response.status_code != 200:
        raise PolicyError(f"OPA answered {response.status_code}")
    try:
        answer = response.json()
    except ValueError as error:
        raise PolicyError("OPA's answer is not JSON") from error

    result = answer.get("result") if isinstance(answer, dict) else None
    if (
        not isinstance(result, dict)
        or result.get("outcome") not in OUTCOMES
        or not isinstance(result.get("reason"), str)
        or not result["reason"]
    ):
        raise PolicyError("OPA's answer holds no decision")
    return Decision(result["outcome"], result["reason"], _revision(answer))


def _revision(answer: dict[str, Any]) -> str:
    """The revision of the one bundle OPA reports having evaluated."""
    provenance = answer.get("provenance")
    bundles = provenance.get("bundles") if isinstance(provenance, dict) else None
    if not isinstance(bundles, dict) or len(bundles) != 1:
        raise PolicyError("OPA reports no single policy bundle")
    (bundle,) = bundles.values()
    revision = bundle.get("revision") if isinstance(bundle, dict) else None
    if not isinstance(revision, str) or not re.fullmatch(REVISION, revision):
        raise PolicyError("OPA reports no policy revision the records can carry")
    return revision
