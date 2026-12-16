"""The OPA client turns every answer that is not a decision into a PolicyError,
and records the revision OPA reports, which is the git tree hash of policy/.
The capabilities file keeps non-deterministic built-ins out of the policy."""

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from briarhedge.policy import PATH, Decision, PolicyError, decide

ROOT = Path(__file__).parent.parent
OPA_URL = "http://127.0.0.1:58181"
REQUEST = {
    "principal": "agent-a",
    "tool": "read_receipt",
    "project": "parcel-desk",
    "time": "2026-12-15T10:00:00Z",
}
DECISION = {"outcome": "allow", "reason": "declared"}
PROVENANCE = {"bundles": {"/bundle.tar.gz": {"revision": "r1"}}}


def policy_tree_hash(scratch: Path) -> str:
    """git's tree hash of policy/ as it is now, through a scratch index."""
    env = {**os.environ, "GIT_INDEX_FILE": str(scratch / "index")}
    subprocess.run(["git", "add", "--", "policy"], cwd=ROOT, env=env, check=True)
    return subprocess.run(
        ["git", "write-tree", "--prefix=policy/"],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def opa_answering(
    handler: Callable[[httpx.Request], httpx.Response],
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url="http://opa", transport=httpx.MockTransport(handler)
    )


def body(answer: Any) -> Callable[[httpx.Request], httpx.Response]:
    return lambda request: httpx.Response(200, json=answer)


def raises(error: Exception) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    return handler


@pytest.mark.anyio
async def test_opa_decides_under_the_revision_of_the_policy_directory(
    tmp_path: Path,
) -> None:
    async with httpx.AsyncClient(base_url=OPA_URL) as client:
        decision = await decide(client, REQUEST)

    assert decision == Decision("allow", "declared", policy_tree_hash(tmp_path))


@pytest.mark.anyio
async def test_a_decision_is_asked_with_provenance() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"result": DECISION, "provenance": PROVENANCE})

    async with opa_answering(handler) as client:
        decision = await decide(client, REQUEST)

    assert decision == Decision("allow", "declared", "r1")
    (request,) = requests
    assert request.url.path == PATH
    assert request.url.params["provenance"] == "true"
    assert json.loads(request.content) == {"input": REQUEST}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "handler",
    [
        pytest.param(lambda request: httpx.Response(500), id="server error"),
        pytest.param(lambda request: httpx.Response(404), id="not found"),
        pytest.param(
            lambda request: httpx.Response(
                500, json={"result": DECISION, "provenance": PROVENANCE}
            ),
            id="server error with a decision",
        ),
        pytest.param(lambda request: httpx.Response(200, text="{"), id="not JSON"),
        pytest.param(body({"provenance": PROVENANCE}), id="no result"),
        pytest.param(body({"result": "allow", "provenance": PROVENANCE}), id="bare"),
        pytest.param(
            body(
                {
                    "result": {"outcome": "x-allow", "reason": "r"},
                    "provenance": PROVENANCE,
                }
            ),
            id="unknown outcome",
        ),
        pytest.param(
            body({"result": {"outcome": "allow"}, "provenance": PROVENANCE}),
            id="no reason",
        ),
        pytest.param(body({"result": DECISION}), id="no provenance"),
        pytest.param(
            body(
                {
                    "result": DECISION,
                    "provenance": {
                        "bundles": {"a": {"revision": "1"}, "b": {"revision": "2"}}
                    },
                }
            ),
            id="two bundles",
        ),
        pytest.param(
            body(
                {"result": DECISION, "provenance": {"bundles": {"a": {"revision": ""}}}}
            ),
            id="no revision",
        ),
        pytest.param(raises(httpx.ConnectError("refused")), id="unreachable"),
        pytest.param(raises(httpx.ReadTimeout("slow")), id="timeout"),
    ],
)
async def test_an_answer_that_is_not_a_decision_is_an_operational_error(
    handler: Callable[[httpx.Request], httpx.Response],
) -> None:
    async with opa_answering(handler) as client:
        with pytest.raises(PolicyError):
            await decide(client, REQUEST)


@pytest.mark.parametrize(
    "call", ["time.now_ns()", 'http.send({"method": "get", "url": "http://x"})']
)
def test_the_capabilities_file_leaves_out_non_deterministic_built_ins(
    call: str,
) -> None:
    check = subprocess.run(
        ["docker", "compose", "run", "--rm", "--quiet-build", "-T", "opa-cli"]
        + ["eval", "--capabilities", "/capabilities.json", call],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    assert check.returncode != 0
    assert "undefined function" in check.stdout + check.stderr
