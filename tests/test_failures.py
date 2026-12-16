"""A failed, missing or malformed answer from OPA, the checker or the database
blocks the call and leaves the approval unconsumed, so a later healthy call can
still dispatch it. A failure of OPA or the checker is recorded as an operational
error; a database error inside the dispatch rolls the whole transaction back,
and nothing is recorded. An unrecognised verdict denies."""

import logging
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import (
    Connections,
    configuration,
    failing_inserts,
    recorded,
    serving,
    stopped_opa,
)
from scripted_checker import PLANTED
from sqlalchemy import Connection
from test_publish import OPERATION, answered, decide, nothing_held, publish, rows

from briarhedge import decision_log
from briarhedge.calls import REASONS
from briarhedge.config import Config

pytestmark = pytest.mark.anyio


async def approved(
    config: Config, connections: Connections, database: Connection
) -> Any:
    """An approved review of the operation, opened with the real policy."""
    async with serving(config, connections) as app:
        review = answered(await publish(app, "agent-a"))
    return decide(database, review["review_id"])


def blocked_and_kept(database: Connection, result: Any, reason: str) -> None:
    """The call was blocked and recorded as an operational error, and nothing
    else changed: no preview, and the approved review still open."""
    error = recorded(database)[-1]
    assert result.is_error
    text = f"blocked: {reason} (decision {error['decision_id']})"
    assert text in result.content[0].text
    assert (error["outcome"], error["reason"], error["policy_revision"]) == (
        "error",
        reason,
        None,
    )
    assert rows(database, "previews") == []
    assert [row["closed_at"] for row in rows(database, "review_requests")] == [None]


async def dispatched_later(
    config: Config, connections: Connections, database: Connection, approval_id: Any
) -> None:
    """A later healthy call consumes the approval the failure left."""
    async with serving(config, connections) as app:
        dispatched = answered(await publish(app, "agent-a"))
    [preview] = rows(database, "previews")
    assert (preview["approval_id"], preview["operation_id"]) == (approval_id, OPERATION)
    assert dispatched["preview_id"] == str(preview["preview_id"])


def failing_opa(failure: str) -> httpx.AsyncClient:
    """An OPA that fails in one way."""
    provenance = {"bundles": {"briarhedge": {"revision": "a-revision"}}}
    answers = {
        "server error": httpx.Response(500),
        "no result": httpx.Response(200, json={"provenance": provenance}),
        "unknown decision": httpx.Response(
            200,
            json={
                "result": {"outcome": "allow-later", "reason": "approved"},
                "provenance": provenance,
            },
        ),
        "not JSON": httpx.Response(200, text="not JSON"),
    }

    def answer(request: httpx.Request) -> httpx.Response:
        if failure == "timed out":
            raise httpx.ReadTimeout("timed out", request=request)
        return answers[failure]

    return httpx.AsyncClient(
        transport=httpx.MockTransport(answer), base_url="http://opa"
    )


@pytest.mark.parametrize(
    "failure",
    [
        "stopped",
        "timed out",
        "server error",
        "no result",
        "unknown decision",
        "not JSON",
    ],
)
async def test_a_policy_failure_blocks_the_dispatch_and_keeps_the_approval(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    failure: str,
) -> None:
    engine, _, runners = connections
    config = configuration(tmp_path, uv_cache)
    approval_id = await approved(config, connections, database)
    if failure == "stopped":
        async with stopped_opa(connections), serving(config, connections) as app:
            result = await publish(app, "agent-a")
    else:
        async with (
            failing_opa(failure) as opa,
            serving(config, (engine, opa, runners)) as app,
        ):
            result = await publish(app, "agent-a")

    blocked_and_kept(database, result, "policy-unavailable")
    await dispatched_later(config, connections, database, approval_id)


@pytest.mark.parametrize(
    ("behaviour", "reason"),
    [
        ("hang", "checker-unavailable"),
        ("crash", "checker-unavailable"),
        ("flood", "checker-unavailable"),
        ("garbage", "checker-malformed"),
        ("wrong-digest", "checker-malformed"),
        ("nul", "checker-malformed"),
        ("surrogate", "checker-malformed"),
    ],
)
async def test_a_checker_failure_blocks_the_dispatch_and_keeps_the_approval(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    behaviour: str,
    reason: str,
) -> None:
    config = configuration(tmp_path, uv_cache)
    approval_id = await approved(config, connections, database)
    failing = configuration(tmp_path, uv_cache, checker=behaviour, timeout=1)
    async with serving(failing, connections) as app:
        result = await publish(app, "agent-a")

    blocked_and_kept(database, result, reason)
    await dispatched_later(config, connections, database, approval_id)


async def test_an_unrecognised_verdict_denies_and_keeps_the_approval(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    config = configuration(tmp_path, uv_cache)
    approval_id = await approved(config, connections, database)
    async with serving(
        configuration(tmp_path, uv_cache, checker="unheard-of"), connections
    ) as app:
        denied = answered(await publish(app, "agent-a"))

    assert (denied["decision"], denied["reason"]) == (
        "deny",
        REASONS["verdict-unrecognised"],
    )
    await dispatched_later(config, connections, database, approval_id)


@pytest.mark.parametrize("behaviour", ["nul", "surrogate"])
async def test_checker_text_the_database_cannot_store_blocks_a_new_operation(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    behaviour: str,
) -> None:
    async with serving(
        configuration(tmp_path, uv_cache, checker=behaviour), connections
    ) as app:
        result = await publish(app, "agent-a")

    [error] = recorded(database)
    assert result.is_error
    assert (error["outcome"], error["reason"]) == ("error", "checker-malformed")
    assert nothing_held(database)


async def test_a_database_error_in_the_dispatch_rolls_it_back_whole(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    config = configuration(tmp_path, uv_cache)
    approval_id = await approved(config, connections, database)
    logged_before = await decision_log.lines(connections[0])
    with failing_inserts(database, "previews"):
        async with serving(config, connections) as app:
            result = await publish(app, "agent-a")

    assert result.is_error
    assert result.content[0].text.endswith("blocked: database-error")
    # Nothing of the transaction is left: no decision, no preview, the
    # operation still open and its approved review unconsumed.
    assert [row["reason"] for row in recorded(database)] == ["review-required"]
    assert rows(database, "previews") == []
    assert [row["state"] for row in rows(database, "operations")] == ["open"]
    assert [row["closed_at"] for row in rows(database, "review_requests")] == [None]
    assert await decision_log.lines(connections[0]) == logged_before
    assert "Traceback" not in caplog.text
    await dispatched_later(config, connections, database, approval_id)


async def test_a_database_error_reports_and_logs_no_content(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    planted = configuration(tmp_path, uv_cache, checker="planted")
    with failing_inserts(database, "stored_copies"):
        async with serving(planted, connections) as app:
            result = await publish(app, "agent-a")

    assert result.is_error
    assert result.content[0].text.endswith("blocked: database-error")
    assert recorded(database) == []
    assert nothing_held(database)
    for marker in PLANTED[:2]:
        assert marker.strip() not in caplog.text
        assert marker.strip() not in result.content[0].text
