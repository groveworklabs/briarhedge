"""The gateway's MCP endpoint, over Streamable HTTP. The only module that uses
the MCP SDK's types (ADR-0001).

Every request carries a bearer token, checked against the hashes in reviewed
configuration; a request without a known token gets 401. The principal comes
only from that token, and no tool parameter carries a digest, verdict, diff,
path or identity (AGENTS.md invariant 6). A project or operation ID outside the
shape every record and the decision log carry (config.Name) is refused like a
missing argument, before anything is asked or recorded. Requests must name a
loopback Host, and an Origin, when present, must be loopback too.

A call that fails in the database is blocked as "blocked: database-error". Its
transaction rolled back, so nothing is recorded, and neither the answer nor the
log carries the error's text.
"""

from collections.abc import Awaitable
from typing import Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl
from sqlalchemy.exc import SQLAlchemyError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from briarhedge import calls
from briarhedge.calls import Services
from briarhedge.config import Config, Name

LOOPBACK = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"],
)
# There is no authorization server: tokens are configured. The SDK requires an
# issuer URL, which it uses only for OAuth routes, and those are off.
AUTH = AuthSettings(
    issuer_url=AnyHttpUrl("http://127.0.0.1:8400"), resource_server_url=None
)


class ConfiguredTokens:
    """The SDK's TokenVerifier over the token hashes in configuration."""

    def __init__(self, config: Config) -> None:
        self._config = config

    async def verify_token(self, token: str) -> AccessToken | None:
        principal = self._config.principal(token)
        if principal is None:
            return None
        return AccessToken(token=token, client_id=principal, scopes=[])


async def health(request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok\n")


def app(services: Services) -> Starlette:
    config = services.config
    server = MCPServer("briarhedge", token_verifier=ConfiguredTokens(config), auth=AUTH)

    def principal() -> str:
        token = get_access_token()
        if token is None:
            raise ToolError("unauthenticated")
        return token.client_id

    async def served[T](call: Awaitable[T]) -> T:
        try:
            return await call
        except calls.Blocked as stopped:
            raise ToolError(str(stopped)) from None
        except SQLAlchemyError:
            # Its transaction rolled back, so nothing is recorded. The error's
            # text, which can hold what the call would have written, is neither
            # answered nor logged.
            raise ToolError("blocked: database-error") from None

    @server.tool()
    async def read_receipt(project: Name) -> dict[str, str]:
        """Read the seeded collection receipt from the project's pinned application."""
        return await served(calls.read_receipt(services, principal(), project))

    @server.tool()
    async def check_patch(project: Name) -> dict[str, str]:
        """Check the project's current patch: the checker's verdict and digests."""
        return await served(calls.check_patch(services, principal(), project))

    @server.tool()
    async def publish_preview(project: Name, operation_id: Name) -> dict[str, Any]:
        """Write a receipt preview of the project's patch, once a reviewer approves.
        Repeat the call under the same operation ID after a pending review."""
        return await served(
            calls.publish_preview(services, principal(), project, operation_id)
        )

    server.custom_route("/health", methods=["GET"])(health)
    # Stateless: no MCP session holds anything between requests (ADR-0001).
    return server.streamable_http_app(
        stateless_http=True, json_response=True, transport_security=LOOPBACK
    )
