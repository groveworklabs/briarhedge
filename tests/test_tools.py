"""read_receipt and check_patch, end to end: through the MCP endpoint, decided by
the test profile's OPA with the real policy, run by an in-process checker
runner, and recorded in a fresh database as the gateway's role."""

import sys
from pathlib import Path

import httpx
import pytest
from conftest import (
    EXAMPLES,
    SCRIPTED,
    Connections,
    call,
    configuration,
    fake_opa,
    recorded,
    revision,
    runs,
    serving,
)
from sqlalchemy import Connection, text

pytestmark = pytest.mark.anyio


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


@pytest.mark.parametrize("tool", ["read_receipt", "check_patch"])
@pytest.mark.parametrize(
    ("outcome", "reason"),
    [
        ("allow", "approved"),
        ("allow", "completed"),
        ("review", "review-required"),
        ("deny", "declared"),
        ("allow", "no-such-reason"),
    ],
)
async def test_an_answer_the_tool_does_not_act_on_blocks_without_the_checker(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    tool: str,
    outcome: str,
    reason: str,
) -> None:
    engine, _, runners = connections
    receipt = [sys.executable, SCRIPTED, "pass"]
    config = configuration(tmp_path, uv_cache, receipt=receipt)
    async with (
        fake_opa(outcome, reason, "permissive") as opa,
        serving(config, (engine, opa, runners)) as app,
    ):
        result = await call(app, "agent-a", tool, "parcel-desk")

    assert result.is_error
    assert runs(tmp_path) == []
    [row] = recorded(database)
    assert (row["outcome"], row["reason"], row["policy_revision"]) == (
        "error",
        "policy-malformed",
        "permissive",
    )
