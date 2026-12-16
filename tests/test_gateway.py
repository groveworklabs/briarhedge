"""The MCP endpoint authenticates every request by its bearer token, refuses
non-loopback Host and Origin headers, and takes the principal only from the
token."""

from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from conftest import http, mcp_client, token
from starlette.applications import Starlette

from briarhedge import calls, gateway
from briarhedge.config import Config

URL = "http://127.0.0.1:8400"
LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
ACCEPT = {"Accept": "application/json, text/event-stream"}

pytestmark = pytest.mark.anyio


@pytest.fixture
async def app(reviewed: dict[str, Any]) -> AsyncIterator[Starlette]:
    """The gateway, with a database, OPA and runners it never reaches here."""
    async with httpx.AsyncClient(base_url="http://127.0.0.1:9") as nowhere:
        services = calls.Services(
            Config.model_validate(reviewed),
            calls.database("postgresql+psycopg://nobody@127.0.0.1:9/none"),
            nowhere,
            nowhere,
        )
        served = gateway.app(services)
        async with served.router.lifespan_context(served):
            yield served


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
    async with mcp_client(app, "agent-a", Origin=URL) as mcp:
        tools = await mcp.list_tools()

    assert tools.tools


async def test_no_tool_parameter_carries_evidence_or_identity(app: Starlette) -> None:
    async with mcp_client(app, "agent-a") as mcp:
        tools = await mcp.list_tools()

    assert {
        tool.name: set(tool.input_schema["properties"]) for tool in tools.tools
    } == {
        "read_receipt": {"project"},
        "check_patch": {"project"},
        "publish_preview": {"project", "operation_id"},
    }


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
async def test_publish_preview_takes_the_principal_from_the_token(
    app: Starlette, principal: str, project: str, denied: bool
) -> None:
    other = "agent-b" if principal == "agent-a" else "agent-a"
    # An argument naming the other agent is not an identity.
    arguments = {"project": project, "operation_id": "op-1", "principal": other}
    async with mcp_client(app, principal) as mcp:
        result = await mcp.call_tool("publish_preview", arguments)

    text = " ".join(getattr(part, "text", "") for part in result.content)
    assert result.is_error
    assert ("denied: other-project" in text) is denied
    # shortcut: until #10 builds publish_preview, an allowed call stops here.
    assert ("publish_preview: not built yet" in text) is not denied


async def test_health_needs_no_token(app: Starlette) -> None:
    async with http(app) as probe:
        response = await probe.get("/health")

    assert (response.status_code, response.text) == (200, "ok\n")
