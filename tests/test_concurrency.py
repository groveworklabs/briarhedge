"""Concurrent first requests and retries of one operation serialise on its
row: fifty groups of ten concurrent calls write one preview per approved
operation and none for any other, and an answer lost after the preview commits
is recovered by retries under the same operation ID. No database connection is
held while the checker runs, and a retry whose checker fails gets what happened
to its operation meanwhile."""

from pathlib import Path
from typing import Any

import anyio
import httpx
import httpx2
import jsonschema  # type: ignore[import-untyped]
import pytest
from conftest import (
    GATEWAY,
    Connections,
    call,
    configuration,
    recorded,
    runs,
    serving,
    token,
)
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from scripted_checker import answer as scripted_answer
from sqlalchemy import Connection, text
from starlette.applications import Starlette
from test_publish import SCHEMA, decide, rows

from briarhedge import runner
from briarhedge.calls import REASONS
from briarhedge.demo import LoseNextAnswer

pytestmark = pytest.mark.anyio


async def publish(app: Starlette, operation: str) -> dict[str, Any]:
    """agent-a's publish_preview answer, a valid preview_request/v1 message."""
    result = await call(
        app, "agent-a", "publish_preview", "parcel-desk", operation_id=operation
    )
    assert not result.is_error, result.content
    message = result.structured_content
    jsonschema.validate(message, SCHEMA)
    assert message["operation_id"] == operation
    answer: dict[str, Any] = message["answer"]
    return answer


async def ten(app: Starlette, operation: str) -> list[dict[str, Any]]:
    """Ten concurrent publish_preview calls for one operation."""
    answers: list[dict[str, Any]] = []

    async def one() -> None:
        answers.append(await publish(app, operation))

    async with anyio.create_task_group() as group:
        for _ in range(10):
            group.start_soon(one)
    return answers


async def test_fifty_groups_of_ten_concurrent_calls_write_one_preview_per_approval(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    # A checker that answers a pass at once, so the groups run quickly.
    passing = tmp_path / "pass.json"
    passing.write_text(scripted_answer("pass"))
    config = configuration(tmp_path, uv_cache)
    fast = {
        name: environment.model_copy(update={"checker": ["/bin/cat", str(passing)]})
        for name, environment in config.projects["parcel-desk"].items()
    }
    config = config.model_copy(update={"projects": {"parcel-desk": fast}})
    approved: set[str] = set()
    async with serving(config, connections) as app:
        for group in range(50):
            operation = f"op-{group:02d}"
            # Ten concurrent first requests open one review.
            opened = await ten(app, operation)
            [review_id] = {answer["review_id"] for answer in opened}
            assert {answer["decision"] for answer in opened} == {"review"}
            # Four groups in five are approved, one in ten rejected, and the
            # rest left pending; then ten concurrent retries.
            if group % 5:
                decide(database, review_id)
                approved.add(operation)
            elif group % 10 == 0:
                decide(database, review_id, approved=False)
            retried = await ten(app, operation)
            decisions = {
                (answer["decision"], answer.get("preview_id")) for answer in retried
            }
            if operation in approved:
                [(decision, preview_id)] = decisions
                assert (decision, preview_id is not None) == ("allow", True)
            elif group % 10 == 0:
                assert decisions == {("deny", None)}
            else:
                assert decisions == {("review", None)}
                assert {answer["review_id"] for answer in retried} == {review_id}

    previews = rows(database, "previews")
    assert {preview["operation_id"] for preview in previews} == approved
    assert len(previews) == len(approved) == 40
    # Zero unapproved previews: each consumed an approval of its own operation.
    approved_previews = database.scalar(
        text(
            "SELECT count(*) FROM previews p JOIN approvals a USING (approval_id)"
            " JOIN review_requests r USING (review_id)"
            " WHERE a.approved AND r.operation_id = p.operation_id"
        )
    )
    assert approved_previews == 40
    assert len(rows(database, "review_requests")) == 50


def lossy(app: Starlette) -> tuple[LoseNextAnswer, Client]:
    """An MCP client for agent-a whose transport can lose an answer."""
    losing = LoseNextAnswer(httpx2.ASGITransport(app))
    client = httpx2.AsyncClient(
        transport=losing,
        base_url=GATEWAY,
        headers={"Authorization": f"Bearer {token('agent-a')}"},
    )
    return losing, Client(streamable_http_client(f"{GATEWAY}/mcp", http_client=client))


async def test_an_answer_lost_after_the_preview_commits_is_recovered_ten_times(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        review = await publish(app, "op-lost")
        decide(database, review["review_id"])
        losing, mcp = lossy(app)
        losing.armed = True
        with pytest.RaisesGroup(httpx2.ReadError, flatten_subgroups=True):
            async with mcp:
                await mcp.call_tool(
                    "publish_preview",
                    {"project": "parcel-desk", "operation_id": "op-lost"},
                )
        [preview] = rows(database, "previews")
        retries = [await publish(app, "op-lost") for _ in range(10)]

    for retry in retries:
        assert (retry["decision"], retry["reason"], retry["preview_id"]) == (
            "allow",
            REASONS["completed"],
            str(preview["preview_id"]),
        )
    assert len(rows(database, "previews")) == 1
    assert [row["reason"] for row in recorded(database)] == [
        "review-required",
        "approved",
        *["completed"] * 10,
    ]
    # The retries asked no checker.
    assert runs(tmp_path) == ["pass", "pass"]


async def test_no_database_connection_is_held_while_the_checker_runs(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    engine = connections[0]
    checkout = anyio.Path(tmp_path / "demo")
    held: list[int] = []

    async def observed() -> dict[str, Any]:
        """A call, and the connections the gateway holds while its checker waits."""
        await (checkout / "started").unlink(missing_ok=True)
        await (checkout / "release").unlink(missing_ok=True)
        answers: list[dict[str, Any]] = []
        async with anyio.create_task_group() as group:

            async def calling() -> None:
                answers.append(await publish(app, "op-held"))

            group.start_soon(calling)
            for _ in range(500):
                if await (checkout / "started").exists():
                    break
                await anyio.sleep(0.01)
            held.append(engine.pool.checkedout())
            await (checkout / "release").write_text("")
        return answers[0]

    config = configuration(tmp_path, uv_cache, checker="wait")
    async with serving(config, connections) as app:
        review = await observed()
        decide(database, review["review_id"])
        dispatched = await observed()

    assert (review["decision"], dispatched["decision"]) == ("review", "allow")
    assert held == [0, 0]


@pytest.mark.parametrize("meanwhile", ["dispatched", "rejected"])
async def test_a_retry_whose_checker_fails_answers_what_happened_meanwhile(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    meanwhile: str,
) -> None:
    engine, opa, runners = connections
    config = configuration(tmp_path, uv_cache)
    async with serving(config, connections) as app:
        review = await publish(app, "op-race")
    if meanwhile == "dispatched":
        decide(database, review["review_id"])
    # This retry's checker gives no answer for two seconds, on a runner of its
    # own; meanwhile the operation completes or is rejected.
    hanging = configuration(tmp_path, uv_cache, checker="hang", timeout=2)
    pid = anyio.Path(tmp_path / "demo" / "child.pid")
    async with (
        httpx.AsyncClient(transport=httpx.ASGITransport(runner.app())) as own_runner,
        serving(hanging, (engine, opa, own_runner)) as slow,
        anyio.create_task_group() as group,
    ):
        answers: list[dict[str, Any]] = []

        async def retry() -> None:
            answers.append(await publish(slow, "op-race"))

        group.start_soon(retry)
        for _ in range(500):
            if await pid.exists():
                break
            await anyio.sleep(0.01)
        if meanwhile == "dispatched":
            async with serving(config, connections) as app:
                written = await publish(app, "op-race")
        else:
            decide(database, review["review_id"], approved=False)

    [answer] = answers
    if meanwhile == "dispatched":
        assert (answer["decision"], answer["reason"], answer["preview_id"]) == (
            "allow",
            REASONS["completed"],
            written["preview_id"],
        )
    else:
        assert (answer["decision"], answer["reason"]) == ("deny", REASONS["rejected"])
    assert "checker-unavailable" not in [row["reason"] for row in recorded(database)]
    assert len(rows(database, "previews")) == (meanwhile == "dispatched")
