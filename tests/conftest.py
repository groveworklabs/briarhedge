import hashlib
import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx2
import pytest
from alembic import command
from alembic.config import Config
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import Connection, create_engine, make_url, text
from starlette.applications import Starlette

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"
RUNNER = "http://checker-runner:8402"
GATEWAY = "http://127.0.0.1:8400"


@pytest.fixture
def anyio_backend() -> str:
    """Async tests run on asyncio, as the services do."""
    return "asyncio"


def token(principal: str) -> str:
    """The bearer token the `reviewed` configuration gives a principal."""
    return f"token-{principal}"


@pytest.fixture
def reviewed() -> dict[str, Any]:
    """A reviewed configuration as TOML loads it. Unlike the example, each agent
    may call a different project, so a test can tell whose token was used."""
    return {
        "agents": {
            principal: {
                "token_sha256": hashlib.sha256(token(principal).encode()).hexdigest(),
                "projects": {project: environment},
            }
            for principal, project, environment in [
                ("agent-a", "parcel-desk", "demo"),
                ("agent-b", "other-desk", "sandbox"),
            ]
        },
        "reviewer": {"name": "reviewer", "password_scrypt": "scrypt:16384:8:1$00$00"},
        "projects": {
            "parcel-desk": {
                "demo": {
                    "checkout": "/checkouts/demo",
                    "checker": ["check"],
                    "receipt": ["render"],
                    "runner": RUNNER,
                }
            },
            "other-desk": {
                "sandbox": {
                    "checkout": "/checkouts/sandbox",
                    "checker": ["check"],
                    "receipt": ["render"],
                    "runner": RUNNER,
                }
            },
        },
    }


def http(app: Starlette, **headers: str) -> httpx2.AsyncClient:
    """An HTTP client to the gateway app, in process."""
    return httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app), base_url=GATEWAY, headers=headers
    )


def mcp_client(app: Starlette, principal: str, **headers: str) -> Client:
    """An MCP client to the gateway app, presenting the principal's token."""
    authorised = http(app, Authorization=f"Bearer {token(principal)}", **headers)
    return Client(streamable_http_client(f"{GATEWAY}/mcp", http_client=authorised))


def alembic() -> Config:
    return Config(toml_file=PYPROJECT)


@pytest.fixture
def database_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A new, empty database, which BRIARHEDGE_DATABASE_URL names for Alembic."""
    server = os.environ["BRIARHEDGE_DATABASE_URL"]
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    name = f"briarhedge_test_{uuid4().hex}"
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(server).set(database=name).render_as_string(hide_password=False)
    monkeypatch.setenv("BRIARHEDGE_DATABASE_URL", url)
    try:
        yield url
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def database(database_url: str) -> Iterator[Connection]:
    """A connection, in autocommit, to a database at the newest revision."""
    command.upgrade(alembic(), "head")
    engine = create_engine(database_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            yield connection
    finally:
        engine.dispose()


@pytest.fixture
def uv_cache() -> str:
    """uv's own cache, so each check does not download its wheels again."""
    return subprocess.run(
        ["uv", "cache", "dir"], check=True, capture_output=True, text=True
    ).stdout.strip()
