"""Pending reviews live only in PostgreSQL, so they survive a restart of every
service of the Compose stack, and a review that expires meanwhile stays invalid.
A restarted PostgreSQL alone is recovered by the running services.

This runs against the stack through its published ports, so only `make
restarts`, which starts the stack, runs it; every other test run skips it."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

import anyio
import httpx
import httpx2
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from briarhedge.calls import REASONS
from briarhedge.demo import Reviewer

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.skipif(
        os.environ.get("BRIARHEDGE_STACK") != "1",
        reason="needs the Compose stack: make restarts",
    ),
]

GATEWAY = "http://127.0.0.1:8400"
REVIEW = "http://127.0.0.1:8401"
SERVICES = ["postgres", "opa", "checker-runner", "gateway", "review"]
# agent-a's checkout, which the demo service may write.
CHECKOUT = "/checkouts/parcel-desk-demo"


async def compose(*arguments: str) -> str:
    done = await anyio.run_process(
        ["docker", "compose", "--profile", "demo", *arguments]
    )
    return done.stdout.decode()


async def credential(name: str) -> str:
    """One of the stack's generated credentials, read from its volume."""
    path = f"/run/briarhedge/demo/{name}"
    read = await compose(
        "run", "--rm", "--no-deps", "--entrypoint", "cat", "setup", path
    )
    return read.strip()


async def sql(statement: str) -> str:
    """A statement run in the stack's PostgreSQL as its owner."""
    ran = await compose(
        "exec", "-T", "postgres", "psql", "--username=postgres", "--no-align",
        "--tuples-only", f"--command={statement}",
    )  # fmt: skip
    return ran.strip()


async def restart(*services: str) -> None:
    await compose("restart", *services)
    await compose("up", "--detach", "--wait", "--no-recreate", "--no-deps", *services)


@asynccontextmanager
async def agent(token: str) -> AsyncIterator[Client]:
    """agent-a's MCP client, on a new connection."""
    headers = {"Authorization": f"Bearer {token}"}
    async with (
        httpx2.AsyncClient(headers=headers, timeout=120) as http,
        Client(streamable_http_client(f"{GATEWAY}/mcp", http_client=http)) as mcp,
    ):
        yield mcp


@asynccontextmanager
async def reviewer(password: str) -> AsyncIterator[Reviewer]:
    """The reviewer, signed in on a new session."""
    async with httpx.AsyncClient(base_url=REVIEW, timeout=30) as http:
        signed_in = Reviewer(http)
        assert await signed_in.sign_in("reviewer", password)
        yield signed_in


async def publish(mcp: Client, operation: str) -> dict[str, Any]:
    arguments = {"project": "parcel-desk", "operation_id": operation}
    result = await mcp.call_tool("publish_preview", arguments)
    assert not result.is_error, result.content
    answer: dict[str, Any] = result.structured_content["answer"]
    return answer


async def test_pending_reviews_survive_restarts_and_expired_ones_stay_invalid() -> None:
    # agent-a's checkout holds the nickname fix, which passes its check.
    prepare = (
        f"rm -rf {CHECKOUT} && cp -r /opt/parcel-desk/app {CHECKOUT} && cd {CHECKOUT}"
        " && git apply /opt/parcel-desk/fixtures/nickname/reference.patch"
    )
    await compose(
        "run", "--rm", "--no-deps", "--entrypoint", "sh", "demo", "-c", prepare
    )
    token = await credential("agent_token")
    password = await credential("reviewer_password")
    run = uuid4().hex[:8]
    operations = {
        label: f"restart-{label}-{run}" for label in ["pending", "approved", "expiring"]
    }
    async with agent(token) as mcp:
        before = {label: await publish(mcp, op) for label, op in operations.items()}
    async with reviewer(password) as signed_in:
        for label in ["approved", "expiring"]:
            await signed_in.decide(before[label]["review_id"], "approve")
    expiring = before["expiring"]["review_id"]
    # This approved review's deadline falls while the services restart.
    await sql(
        "UPDATE review_requests SET expires_at = clock_timestamp()"
        f" + interval '2 seconds' WHERE review_id = '{expiring}'"
    )

    await restart(*SERVICES)

    passed = await sql(
        "SELECT expires_at < clock_timestamp() FROM review_requests"
        f" WHERE review_id = '{expiring}'"
    )
    assert passed == "t"
    async with agent(token) as mcp:
        pending = await publish(mcp, operations["pending"])
        approved = await publish(mcp, operations["approved"])
        expired = await publish(mcp, operations["expiring"])
    async with reviewer(password) as signed_in:
        listed = {p["operation_id"]: p["preview_id"] for p in await signed_in.listing()}

    # The pending review is the same, with the same expiry.
    assert (pending["decision"], pending["reason"]) == (
        "review",
        REASONS["review-pending"],
    )
    assert [pending[key] for key in ["review_id", "expires_at"]] == [
        before["pending"][key] for key in ["review_id", "expires_at"]
    ]
    # The approval given before the restart dispatches after it.
    assert (approved["decision"], approved["reason"]) == ("allow", REASONS["approved"])
    assert listed[operations["approved"]] == approved["preview_id"]
    # The review that expired meanwhile stays void: a new review opens, and its
    # approval writes nothing.
    assert (expired["decision"], expired["reason"]) == (
        "review",
        REASONS["review-expired"],
    )
    assert expired["review_id"] != expiring
    assert operations["expiring"] not in listed
    assert operations["pending"] not in listed

    # PostgreSQL alone restarts under the running services, which recover.
    await restart("postgres")
    async with agent(token) as mcp:
        again = await publish(mcp, operations["pending"])
    async with reviewer(password) as signed_in:
        relisted = {
            p["operation_id"]: p["preview_id"] for p in await signed_in.listing()
        }

    assert again["review_id"] == pending["review_id"]
    assert relisted == listed
