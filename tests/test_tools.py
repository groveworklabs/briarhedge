"""read_receipt and check_patch, end to end: through the MCP endpoint, decided by
the test profile's OPA with the real policy, run by an in-process checker
runner, and recorded in a fresh database as the gateway's role."""

import hashlib
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import RUNNER, mcp_client, token
from sqlalchemy import Connection, text
from starlette.applications import Starlette

from briarhedge import calls, gateway, policy, runner
from briarhedge.config import Config

OPA = "http://127.0.0.1:58181"
SCRIPTED = str(Path(__file__).with_name("scripted_checker.py"))
PARCEL_DESK = Path(__file__).parents[1] / ".parcel-desk"
EXAMPLES = PARCEL_DESK / "contract" / "messages" / "preview_request" / "v1" / "examples"
RENDER = [sys.executable, "-m", "briarhedge.receipt"]
RENDER += ["--parcel-desk", str(PARCEL_DESK), "ord-1001"]

pytestmark = pytest.mark.anyio
Connections = tuple[Any, httpx.AsyncClient, httpx.AsyncClient]


def configuration(
    tmp_path: Path,
    uv_cache: str,
    checker: str = "pass",
    receipt: list[str] = RENDER,
    agent_b: dict[str, str] | None = None,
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
            "runner": RUNNER,
        }
    agents = {"agent-a": {"parcel-desk": "demo"}, "agent-b": {"parcel-desk": "sandbox"}}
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


async def call(app: Starlette, principal: str, tool: str, project: str) -> Any:
    async with mcp_client(app, principal) as mcp:
        return await mcp.call_tool(tool, {"project": project})


async def revision(connections: Connections) -> str:
    """The revision the test profile's OPA reports now."""
    asked = {"principal": "agent-a", "tool": "read_receipt", "project": "parcel-desk"}
    return (await policy.decide(connections[1], asked)).policy_revision


def recorded(database: Connection) -> list[dict[str, Any]]:
    """Every action record with its decision; each record must have exactly one."""
    rows = database.execute(
        text(
            "SELECT a.*, d.decision_id, d.outcome, d.reason, d.policy_revision"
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


async def test_read_receipt_returns_the_seeded_receipt_and_a_decision_id(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        result = await call(app, "agent-a", "read_receipt", "parcel-desk")

    answer = result.structured_content
    example = (EXAMPLES / "receipt-ord-1001.txt").read_text(encoding="utf-8")
    assert not result.is_error
    assert (answer["decision"], answer["receipt"]) == ("allow", example)
    [row] = recorded(database)
    assert str(row["decision_id"]) == answer["decision_id"]
    assert {key: row[key] for key in ["principal", "tool", "arguments", "project"]} == {
        "principal": "agent-a",
        "tool": "read_receipt",
        "arguments": {"project": "parcel-desk"},
        "project": "parcel-desk",
    }
    assert (row["environment"], row["patch_digest"], row["operation_id"]) == (
        "demo",
        None,
        None,
    )
    assert (row["outcome"], row["reason"]) == ("allow", "declared")
    assert row["policy_revision"] == await revision(connections)


@pytest.mark.parametrize(
    "verdict", ["pass", "fail", "stale", "missing", "inconclusive", "unheard-of"]
)
async def test_check_patch_asks_afresh_and_returns_the_verdict_and_digests(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    verdict: str,
) -> None:
    config = configuration(tmp_path, uv_cache, checker=verdict)
    async with serving(config, connections) as app:
        first = await call(app, "agent-b", "check_patch", "parcel-desk")
        second = await call(app, "agent-b", "check_patch", "parcel-desk")

    assert runs(tmp_path) == [verdict, verdict]
    rows = recorded(database)
    for result, row in zip([first, second], rows, strict=True):
        answer = result.structured_content
        assert answer["decision"] == "allow"
        assert answer["verdict"] == verdict
        assert answer["decision_id"] == str(row["decision_id"])
        assert (answer["patch_digest"], answer["evidence_digest"]) == (
            row["patch_digest"],
            row["evidence_digest"],
        )
        assert (row["principal"], row["environment"]) == ("agent-b", "sandbox")
        assert (row["outcome"], row["reason"]) == ("allow", "declared")
        assert row["policy_revision"] == await revision(connections)
    assert rows[0]["decision_id"] != rows[1]["decision_id"]


@pytest.mark.parametrize(
    ("principal", "tool", "project", "reason", "environment"),
    [
        ("agent-b", "read_receipt", "parcel-desk", "undeclared-tool", "sandbox"),
        ("agent-a", "check_patch", "other-desk", "other-project", None),
        ("agent-a", "read_receipt", "other-desk", "other-project", None),
    ],
)
async def test_an_undeclared_tool_or_another_project_is_denied_and_recorded(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    principal: str,
    tool: str,
    project: str,
    reason: str,
    environment: str | None,
) -> None:
    receipt = [sys.executable, SCRIPTED, "pass"]
    config = configuration(tmp_path, uv_cache, receipt=receipt)
    async with serving(config, connections) as app:
        result = await call(app, principal, tool, project)

    answer = result.structured_content
    assert (answer["decision"], answer["reason"]) == ("deny", reason)
    assert runs(tmp_path) == []
    [row] = recorded(database)
    assert str(row["decision_id"]) == answer["decision_id"]
    assert (row["principal"], row["tool"], row["environment"]) == (
        principal,
        tool,
        environment,
    )
    assert (row["outcome"], row["reason"]) == ("deny", reason)
    assert row["policy_revision"] == await revision(connections)


async def test_a_project_the_configuration_omits_is_denied_even_if_policy_allows(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    config = configuration(tmp_path, uv_cache, agent_b={})
    async with serving(config, connections) as app:
        result = await call(app, "agent-b", "check_patch", "parcel-desk")

    assert result.structured_content["reason"] == "other-project"
    assert runs(tmp_path) == []
    [row] = recorded(database)
    assert (row["outcome"], row["environment"]) == ("deny", None)
    assert row["policy_revision"] == await revision(connections)


@pytest.mark.parametrize(
    ("tool", "behaviour", "reason"),
    [
        ("check_patch", "crash", "checker-unavailable"),
        ("check_patch", "hang", "checker-unavailable"),
        ("check_patch", "garbage", "checker-malformed"),
        ("read_receipt", "crash", "checker-unavailable"),
    ],
)
async def test_a_checker_without_an_answer_blocks_and_is_recorded(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    tool: str,
    behaviour: str,
    reason: str,
) -> None:
    config = configuration(
        tmp_path,
        uv_cache,
        checker=behaviour,
        receipt=[sys.executable, SCRIPTED, behaviour],
    )
    config = config.model_copy(
        update={
            "projects": {
                "parcel-desk": {
                    name: environment.model_copy(update={"timeout": 1})
                    for name, environment in config.projects["parcel-desk"].items()
                }
            }
        }
    )
    async with serving(config, connections) as app:
        result = await call(app, "agent-a", tool, "parcel-desk")

    [row] = recorded(database)
    text = " ".join(part.text for part in result.content)
    assert result.is_error
    assert f"blocked: {reason} (decision {row['decision_id']})" in text
    assert (row["outcome"], row["reason"], row["patch_digest"]) == (
        "error",
        reason,
        None,
    )
    assert row["policy_revision"] == await revision(connections)


async def test_without_a_policy_answer_the_call_is_blocked_and_recorded(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    engine, _, runners = connections
    async with (
        httpx.AsyncClient(base_url="http://127.0.0.1:9") as no_opa,
        serving(configuration(tmp_path, uv_cache), (engine, no_opa, runners)) as app,
    ):
        result = await call(app, "agent-a", "check_patch", "parcel-desk")

    assert result.is_error
    assert runs(tmp_path) == []
    [row] = recorded(database)
    assert (row["outcome"], row["reason"], row["policy_revision"]) == (
        "error",
        "policy-unavailable",
        None,
    )


async def test_the_gateway_acts_as_its_own_role(connections: Connections) -> None:
    async with connections[0].connect() as connection:
        role = await connection.scalar(text("SELECT current_user"))

    assert role == "briarhedge_gateway"
