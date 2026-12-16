import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from collections.abc import AsyncIterator, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

import anyio
import httpx
import httpx2
import pytest
from alembic import command
from alembic.config import Config as Alembic
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import Connection, create_engine, func, insert, make_url, text
from starlette.applications import Starlette

from briarhedge import calls, gateway, policy, review, runner
from briarhedge.config import Config
from briarhedge.tables import (
    action_records,
    operations,
    review_requests,
    stored_copies,
)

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


def alembic() -> Alembic:
    return Alembic(toml_file=PYPROJECT)


@contextmanager
def as_role(connection: Connection, role: str) -> Iterator[None]:
    connection.execute(text(f"SET ROLE {role}"))
    try:
        yield
    finally:
        connection.execute(text("RESET ROLE"))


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
    # In a thread of its own: Alembic's env.py runs its own event loop, and
    # Playwright's fixtures may already run one in this thread.
    with ThreadPoolExecutor(1) as migrating:
        migrating.submit(command.upgrade, alembic(), "head").result()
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


# End to end through the gateway: the configuration the expectation table
# assumes, the test profile's OPA, an in-process runner and a fresh database.

OPA = "http://127.0.0.1:58181"
SCRIPTED = str(Path(__file__).with_name("scripted_checker.py"))
PARCEL_DESK = Path(__file__).parents[1] / ".parcel-desk"
EXAMPLES = PARCEL_DESK / "contract" / "messages" / "preview_request" / "v1" / "examples"
RENDER = [sys.executable, "-m", "briarhedge.receipt"]
RENDER += ["--parcel-desk", str(PARCEL_DESK), "ord-1001"]

Connections = tuple[Any, httpx.AsyncClient, httpx.AsyncClient]


def configuration(
    tmp_path: Path,
    uv_cache: str,
    checker: str = "pass",
    receipt: list[str] = RENDER,
    agent_a: dict[str, str] | None = None,
    agent_b: dict[str, str] | None = None,
    timeout: int = 300,
) -> Config:
    """The configuration the expectation table assumes, with a scripted checker."""
    environments = {}
    for name in ["demo", "sandbox"]:
        (tmp_path / name).mkdir(exist_ok=True)
        environments[name] = {
            "checkout": str(tmp_path / name),
            "checker": [sys.executable, SCRIPTED, checker],
            "receipt": receipt,
            "variables": {"PATH": os.environ["PATH"], "UV_CACHE_DIR": uv_cache},
            "timeout": timeout,
            "runner": RUNNER,
        }
    agents = {"agent-a": {"parcel-desk": "demo"}, "agent-b": {"parcel-desk": "sandbox"}}
    if agent_a is not None:
        agents["agent-a"] = agent_a
    if agent_b is not None:
        agents["agent-b"] = agent_b
    return Config.model_validate(
        {
            "agents": {
                principal: {
                    "token_sha256": hashlib.sha256(
                        token(principal).encode()
                    ).hexdigest(),
                    "projects": projects,
                }
                for principal, projects in agents.items()
            },
            "reviewer": {"name": "reviewer", "password_scrypt": "scrypt:1:1:1$00$00"},
            "projects": {"parcel-desk": environments},
        }
    )


@pytest.fixture
async def connections(
    database: Connection, database_url: str
) -> AsyncIterator[Connections]:
    """The gateway's database engine, OPA and an in-process checker runner."""
    engine = calls.database(database_url)
    async with (
        httpx.AsyncClient(base_url=OPA) as opa,
        httpx.AsyncClient(transport=httpx.ASGITransport(runner.app())) as runners,
    ):
        yield engine, opa, runners
    await engine.dispose()


@asynccontextmanager
async def serving(config: Config, connections: Connections) -> AsyncIterator[Starlette]:
    app = gateway.app(calls.Services(config, *connections))
    async with app.router.lifespan_context(app):
        yield app


async def call(
    app: Starlette, principal: str, tool: str, project: str, **arguments: str
) -> Any:
    async with mcp_client(app, principal) as mcp:
        return await mcp.call_tool(tool, {"project": project, **arguments})


async def revision(connections: Connections) -> str:
    """The revision the test profile's OPA reports now."""
    asked = {"principal": "agent-a", "tool": "read_receipt", "project": "parcel-desk"}
    return (await policy.decide(connections[1], asked)).policy_revision


def recorded(database: Connection) -> list[dict[str, Any]]:
    """Every action record with its decision; each record must have exactly one."""
    rows = database.execute(
        text(
            "SELECT a.*, d.decision_id, d.outcome, d.reason, d.policy_revision,"
            " d.decided_at"
            " FROM action_records a LEFT JOIN decisions d USING (action_record_id)"
            " ORDER BY a.recorded_at"
        )
    )
    found = [dict(row._mapping) for row in rows]
    assert all(row["decision_id"] is not None for row in found)
    assert database.scalar(text("SELECT count(*) FROM decisions")) == len(found)
    return found


def runs(tmp_path: Path) -> list[str]:
    """The scripted checker's runs, in both checkouts."""
    return [
        line
        for name in ["demo", "sandbox"]
        if (tmp_path / name / "runs").exists()
        for line in (tmp_path / name / "runs").read_text().splitlines()
    ]


async def compose(*arguments: str) -> None:
    """docker compose, on the test profile."""
    command = ["docker", "compose", "--profile", "test", *arguments]
    await anyio.run_process(command, cwd=PYPROJECT.parent)


@asynccontextmanager
async def stopped_opa(connections: Connections) -> AsyncIterator[None]:
    """The test profile's OPA, stopped, then started again and answering."""
    await compose("stop", "opa-test")
    try:
        yield
    finally:
        await compose("start", "opa-test")
        for _ in range(150):
            try:
                await revision(connections)
                break
            except policy.PolicyError:
                await anyio.sleep(0.2)
        else:
            raise AssertionError("OPA did not answer again")


@contextmanager
def failing_inserts(database: Connection, table: str) -> Iterator[None]:
    """Every insert into the table fails inside its transaction, as a database
    error would."""
    database.execute(
        text(
            "CREATE FUNCTION injected_failure() RETURNS trigger LANGUAGE plpgsql"
            " AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$"
        )
    )
    database.execute(
        text(
            f"CREATE TRIGGER injected_failure BEFORE INSERT ON {table}"
            " FOR EACH ROW EXECUTE FUNCTION injected_failure()"
        )
    )
    try:
        yield
    finally:
        database.execute(text(f"DROP TRIGGER injected_failure ON {table}"))
        database.execute(text("DROP FUNCTION injected_failure()"))


def replaced_bundle(original: Path, replaced: Path, revision: str) -> None:
    """A copy of a policy bundle that differs only in its revision."""
    with (
        tarfile.open(original) as source,
        tarfile.open(replaced, "w:gz") as target,
    ):
        for member in source.getmembers():
            read = source.extractfile(member)
            data = read.read() if read is not None else b""
            if member.name.lstrip("/") == ".manifest":
                manifest = json.loads(data) | {"revision": revision}
                data = json.dumps(manifest).encode()
            member.size = len(data)
            target.addfile(member, io.BytesIO(data))


@asynccontextmanager
async def replaced_policy(
    connections: Connections, directory: Path
) -> AsyncIterator[str]:
    """The test profile's OPA after its bundle file is replaced by one under a
    new revision, which OPA loads by watching the file; the original is copied
    back afterwards. Yields the new revision."""

    async def reporting(expected: str) -> None:
        for _ in range(150):
            if await revision(connections) == expected:
                return
            await anyio.sleep(0.2)
        raise AssertionError(f"OPA never reported revision {expected}")

    original, replaced = directory / "bundle.tar.gz", directory / "replaced.tar.gz"
    before = await revision(connections)
    new = f"replaced-{uuid4().hex[:12]}"
    await compose("cp", "opa-test:/bundle.tar.gz", str(original))
    replaced_bundle(original, replaced, new)
    try:
        await compose("cp", str(replaced), "opa-test:/bundle.tar.gz")
        await reporting(new)
        yield new
    finally:
        await compose("cp", str(original), "opa-test:/bundle.tar.gz")
        await reporting(before)


def fake_opa(outcome: str, reason: str, revision: str) -> httpx.AsyncClient:
    """An OPA whose policy gives every call this decision, whatever the facts."""

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "result": {"outcome": outcome, "reason": reason},
                "provenance": {"bundles": {"briarhedge": {"revision": revision}}},
            },
        )

    return httpx.AsyncClient(
        transport=httpx.MockTransport(answer), base_url="http://opa"
    )


# The review service: a reviewer password, and pending reviews as the gateway
# leaves them.

REVIEWER_PASSWORD = "correct horse battery staple"
SITE = "http://127.0.0.1:8401"


@pytest.fixture
def reviewer_config(reviewed: dict[str, Any]) -> Config:
    """The `reviewed` configuration with a real hash of REVIEWER_PASSWORD."""
    hashed = review.scrypt_hash(REVIEWER_PASSWORD, n=2**14)
    reviewed["reviewer"]["password_scrypt"] = hashed
    return Config.model_validate(reviewed)


def pending_review(
    database: Connection,
    patch: str = "diff --git a/receipt b/receipt\n",
    operation_id: str = "op-0001",
    requested: str = "0 seconds",
    expires: str = "10 minutes",
    test_summary: str = "show-nickname: pass",
) -> str:
    """A review, opened `requested` ago and expiring `expires` after that, of a
    publish_preview whose stored diff is `patch`."""
    digest = "sha256:" + hashlib.sha256(patch.encode()).hexdigest()
    record_id = database.scalar(
        insert(action_records)
        .values(
            principal="agent-a",
            tool="publish_preview",
            arguments={"project": "parcel-desk", "operation_id": operation_id},
            project="parcel-desk",
            environment="demo",
            operation_id=operation_id,
            patch_digest=digest,
            evidence_digest="sha256:" + "e" * 64,
        )
        .returning(action_records.c.action_record_id)
    )
    database.execute(
        insert(stored_copies).values(
            action_record_id=record_id, patch=patch, test_summary=test_summary
        )
    )
    database.execute(
        insert(operations).values(
            operation_id=operation_id,
            principal="agent-a",
            project="parcel-desk",
            environment="demo",
            patch_digest=digest,
            evidence_digest="sha256:" + "e" * 64,
        )
    )
    opened = func.clock_timestamp() - text(f"interval '{requested}'")
    return str(
        database.scalar(
            insert(review_requests)
            .values(
                operation_id=operation_id,
                action_record_id=record_id,
                policy_revision="policy-r1",
                requested_at=opened,
                expires_at=opened + text(f"interval '{expires}'"),
            )
            .returning(review_requests.c.review_id)
        )
    )


@pytest.fixture
async def site(
    reviewer_config: Config, database: Connection, database_url: str
) -> AsyncIterator[httpx.AsyncClient]:
    engine = review.database(database_url)
    transport = httpx.ASGITransport(review.app(reviewer_config, engine))
    async with httpx.AsyncClient(transport=transport, base_url=SITE) as client:
        yield client
    await engine.dispose()
