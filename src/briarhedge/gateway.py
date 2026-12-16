"""The gateway's MCP endpoint, over Streamable HTTP. The only module that uses
the MCP SDK's types (ADR-0001).

Every request carries a bearer token, checked against the hashes in reviewed
configuration; a request without a known token gets 401. The principal comes
only from that token, and no tool parameter carries a digest, verdict, diff,
path or identity (AGENTS.md invariant 6). Requests must name a loopback Host,
and an Origin, when present, must be loopback too.
"""

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from briarhedge.config import Config, Environment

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


def app(config: Config) -> Starlette:
    server = MCPServer("briarhedge", token_verifier=ConfiguredTokens(config), auth=AUTH)

    def environment(project: str) -> Environment:
        """The caller's environment for the project; an undeclared project is denied."""
        token = get_access_token()
        if token is None:
            raise ToolError("unauthenticated")
        found = config.environment(token.client_id, project)
        if found is None:
            raise ToolError("denied: other-project")
        return found

    # shortcut: the tools stop after resolving the call until #9 and #10 build them.
    @server.tool()
    async def read_receipt(project: str) -> str:
        """Read the seeded collection receipt from the project's application."""
        environment(project)
        raise ToolError("read_receipt: not built yet")

    @server.tool()
    async def check_patch(project: str) -> str:
        """Check the project's current patch and report the checker's verdict."""
        environment(project)
        raise ToolError("check_patch: not built yet")

    @server.tool()
    async def publish_preview(project: str, operation_id: str) -> str:
        """Write a receipt preview of the project's patch, once a reviewer approves."""
        environment(project)
        raise ToolError("publish_preview: not built yet")

    server.custom_route("/health", methods=["GET"])(health)
    # Stateless: no MCP session holds anything between requests (ADR-0001).
    return server.streamable_http_app(
        stateless_http=True, json_response=True, transport_security=LOOPBACK
    )
