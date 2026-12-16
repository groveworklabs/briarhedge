"""The MCP endpoint authenticates every request by its bearer token, refuses
non-loopback Host and Origin headers, and takes the principal only from the
token."""

from collections.abc import AsyncIterator
from typing import Any

import httpx2
import pytest
from conftest import token
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from starlette.applications import Starlette

from briarhedge import gateway
from briarhedge.config import Config

URL = "http://127.0.0.1:8400"
LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
ACCEPT = {"Accept": "application/json, text/event-stream"}

pytestmark = pytest.mark.anyio


@pytest.fixture
async def app(reviewed: dict[str, Any]) -> AsyncIterator[Starlette]:
    served = gateway.app(Config.model_validate(reviewed))
    async with served.router.lifespan_context(served):
        yield served


def http(app: Starlette, **headers: str) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app), base_url=URL, headers=headers
    )


def client(app: Starlette, principal: str, **headers: str) -> Client:
    """An MCP client presenting the principal's token."""
    authorised = http(app, Authorization=f"Bearer {token(principal)}", **headers)
    return Client(streamable_http_client(f"{URL}/mcp", http_client=authorised))


@pytest.mark.parametrize(
    "authorization",
    [None, "Bearer unknown", f"Basic {token('agent-a')}", "Bearer "],
    ids=["none", "unknown", "not bearer", "empty"],
)
async def test_a_request_without_a_known_token_gets_401(
    app: Starlette, authorization: str | None
) -> None:
    headers = ACCEPT | ({"Authorization": authorization} if authorization else {})
    async with http(app, **headers) as unauthenticated:
        response = await unauthenticated.post("/mcp", json=LIST_TOOLS)

    assert response.status_code == 401


async def test_the_stored_hash_is_not_a_token(
    app: Starlette, reviewed: dict[str, Any]
) -> None:
    stored = reviewed["agents"]["agent-a"]["token_sha256"]
    async with http(app, Authorization=f"Bearer {stored}", **ACCEPT) as presenting:
        response = await presenting.post("/mcp", json=LIST_TOOLS)

    assert response.status_code == 401


@pytest.mark.parametrize("origin", ["http://evil.example", "null", "https://127.0.0.1"])
async def test_a_request_from_a_non_loopback_origin_is_refused(
    app: Starlette, origin: str
) -> None:
    headers = {"Authorization": f"Bearer {token('agent-a')}", "Origin": origin}
    async with http(app, **headers, **ACCEPT) as browser:
        response = await browser.post("/mcp", json=LIST_TOOLS)

    assert response.status_code == 403


async def test_a_request_to_a_non_loopback_host_is_refused(app: Starlette) -> None:
    headers = {"Authorization": f"Bearer {token('agent-a')}", "Host": "evil.example"}
    async with http(app, **headers, **ACCEPT) as rebound:
        response = await rebound.post("/mcp", json=LIST_TOOLS)

    assert response.status_code == 421


async def test_a_loopback_origin_is_served(app: Starlette) -> None:
    async with client(app, "agent-a", Origin=URL) as mcp:
        tools = await mcp.list_tools()

    assert tools.tools


async def test_no_tool_parameter_carries_evidence_or_identity(app: Starlette) -> None:
    async with client(app, "agent-a") as mcp:
        tools = await mcp.list_tools()

    assert {
        tool.name: set(tool.input_schema["properties"]) for tool in tools.tools
    } == {
        "read_receipt": {"project"},
        "check_patch": {"project"},
        "publish_preview": {"project", "operation_id"},
    }


@pytest.mark.parametrize("tool", ["read_receipt", "check_patch", "publish_preview"])
@pytest.mark.parametrize(
    ("principal", "project", "denied"),
    [
        ("agent-a", "parcel-desk", False),
        ("agent-a", "other-desk", True),
        ("agent-b", "parcel-desk", True),
        ("agent-b", "other-desk", False),
        ("agent-a", "undeclared-desk", True),
    ],
)
async def test_each_tool_takes_the_principal_from_the_token(
    app: Starlette, tool: str, principal: str, project: str, denied: bool
) -> None:
    other = "agent-b" if principal == "agent-a" else "agent-a"
    # An argument naming the other agent is not an identity.
    arguments = {"project": project, "operation_id": "op-1", "principal": other}
    async with client(app, principal) as mcp:
        result = await mcp.call_tool(tool, arguments)

    text = " ".join(getattr(part, "text", "") for part in result.content)
    assert result.is_error
    assert ("denied: other-project" in text) is denied
    # shortcut: until #9 and #10 build the tools, an allowed call stops here.
    assert (f"{tool}: not built yet" in text) is not denied


async def test_health_needs_no_token(app: Starlette) -> None:
    async with http(app) as probe:
        response = await probe.get("/health")

    assert (response.status_code, response.text) == (200, "ok\n")
