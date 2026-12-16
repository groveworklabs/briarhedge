"""The decision log is written from committed rows: every decision and reviewer
action exactly once, nothing rolled back, operational errors apart from
denials, and only allowlisted fields, so nothing the agent wrote leaks."""

import json
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from conftest import (
    SCRIPTED,
    Connections,
    as_role,
    call,
    configuration,
    fake_opa,
    runs,
    serving,
    token,
)
from scripted_checker import PLANTED
from sqlalchemy import Connection, create_engine, text

from briarhedge import decision_log
from briarhedge.cli import main

pytestmark = pytest.mark.anyio
ALLOWED = set(decision_log.Decision.model_fields) | set(
    decision_log.ReviewerAction.model_fields
)


def decide(database: Connection, result: Any, approved: bool) -> None:
    review_id = result.structured_content["answer"]["review_id"]
    with as_role(database, "briarhedge_review"):
        database.execute(
            text(
                "INSERT INTO approvals (review_id, reviewer, approved)"
                " VALUES (:review_id, 'reviewer', :approved)"
            ),
            {"review_id": review_id, "approved": approved},
        )


async def scenario(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    """Calls that leave every kind of decision, and both reviewer actions,
    with markers planted in the patch, the test output and the receipt."""
    receipt = [sys.executable, SCRIPTED, "planted-receipt"]
    planted = configuration(tmp_path, uv_cache, checker="planted", receipt=receipt)
    async with serving(planted, connections) as app:
        await call(app, "agent-a", "read_receipt", "parcel-desk")
        await call(app, "agent-a", "check_patch", "parcel-desk")
        opened = await call(
            app, "agent-a", "publish_preview", "parcel-desk", operation_id="op-1"
        )
        decide(database, opened, approved=True)
        await call(
            app, "agent-a", "publish_preview", "parcel-desk", operation_id="op-1"
        )
        await call(
            app, "agent-a", "publish_preview", "parcel-desk", operation_id="op-1"
        )
        await call(app, "agent-b", "read_receipt", "parcel-desk")
        rejected = await call(
            app, "agent-b", "publish_preview", "parcel-desk", operation_id="op-2"
        )
        decide(database, rejected, approved=False)
        await call(
            app, "agent-b", "publish_preview", "parcel-desk", operation_id="op-2"
        )
    crashing = configuration(tmp_path, uv_cache, checker="crash")
    async with serving(crashing, connections) as app:
        await call(
            app, "agent-a", "publish_preview", "parcel-desk", operation_id="op-3"
        )


async def logged(connections: Connections) -> list[dict[str, Any]]:
    return [
        json.loads(line.model_dump_json())
        for line in await decision_log.lines(connections[0])
    ]


async def test_every_committed_decision_and_reviewer_action_appears_once(
    connections: Connections,
    database: Connection,
    database_url: str,
    tmp_path: Path,
    uv_cache: str,
) -> None:
    await scenario(connections, database, tmp_path, uv_cache)
    # A decision that rolls back with its transaction.
    transactional = create_engine(database_url)
    with transactional.connect() as writer:
        rolled_back = writer.scalar(
            text(
                "WITH record AS (INSERT INTO action_records"
                " (principal, tool, arguments, project)"
                " VALUES ('agent-a', 'read_receipt', '{}', 'parcel-desk')"
                " RETURNING action_record_id)"
                " INSERT INTO decisions (action_record_id, outcome, reason)"
                " SELECT action_record_id, 'allow', 'declared' FROM record"
                " RETURNING decision_id"
            )
        )
        writer.rollback()
    transactional.dispose()

    lines = await logged(connections)

    decided = [line for line in lines if line["event"] == "decision"]
    reviewed = [line for line in lines if line["event"] == "review"]
    committed = {
        str(row[0])
        for row in database.execute(text("SELECT decision_id FROM decisions"))
    }
    assert sorted(line["decision_id"] for line in decided) == sorted(committed)
    assert str(rolled_back) not in committed | {line["decision_id"] for line in decided}
    approvals = database.scalar(text("SELECT count(*) FROM approvals"))
    assert len(reviewed) == approvals == 2
    assert [line["decided_at"] for line in lines] == sorted(
        line["decided_at"] for line in lines
    )
    assert all(line["decided_at"].endswith("Z") for line in lines)


async def test_a_preview_has_its_decision_reviewer_and_evidence_in_the_log(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    await scenario(connections, database, tmp_path, uv_cache)

    lines = await logged(connections)

    preview_id = str(database.scalar(text("SELECT preview_id FROM previews")))
    [dispatched] = [line for line in lines if line.get("reason") == "approved"]
    assert (dispatched["operation_id"], dispatched["preview_id"]) == (
        "op-1",
        preview_id,
    )
    assert dispatched["evidence_digest"].startswith("sha256:")
    assert dispatched["policy_revision"]
    [approval] = [
        line
        for line in lines
        if line["event"] == "review" and line["operation_id"] == "op-1"
    ]
    assert (approval["reviewer"], approval["outcome"]) == ("reviewer", "approved")
    [opened] = [
        line
        for line in lines
        if line.get("reason") == "review-required" and line["operation_id"] == "op-1"
    ]
    assert opened["review_id"] == approval["review_id"]
    # A decision line names a review only when that decision opened it.
    assert {
        line["reason"]
        for line in lines
        if line["event"] == "decision" and line["review_id"] is not None
    } == {"review-required"}


async def test_operational_errors_have_their_own_outcome(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    await scenario(connections, database, tmp_path, uv_cache)

    outcomes = {
        (line["outcome"], line["reason"])
        for line in await logged(connections)
        if line["event"] == "decision"
    }

    assert ("error", "checker-unavailable") in outcomes
    assert ("deny", "undeclared-tool") in outcomes
    assert ("deny", "rejected") in outcomes
    assert {outcome for outcome, _ in outcomes} == {"allow", "deny", "review", "error"}


async def test_nothing_the_agent_wrote_or_any_credential_appears(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    await scenario(connections, database, tmp_path, uv_cache)
    # The markers did reach the database.
    stored = database.execute(
        text("SELECT patch, test_summary FROM stored_copies")
    ).all()
    assert (PLANTED[0], PLANTED[1]) in [tuple(row) for row in stored]

    lines = await logged(connections)
    text_ = json.dumps(lines)

    for planted in [*PLANTED, "PLANTED-", token("agent-a"), token("agent-b")]:
        assert planted.strip() not in text_
    for line in lines:
        assert set(line) <= ALLOWED


def test_the_command_writes_the_log_as_json_lines(
    database: Connection, tmp_path: Path
) -> None:
    database.execute(
        text(
            "WITH record AS (INSERT INTO action_records"
            " (principal, tool, arguments, project)"
            " VALUES ('agent-b', 'read_receipt', '{}', 'parcel-desk')"
            " RETURNING action_record_id)"
            " INSERT INTO decisions"
            " (action_record_id, outcome, reason, policy_revision)"
            " SELECT action_record_id, 'deny', 'undeclared-tool', 'r1' FROM record"
        )
    )
    output = tmp_path / "decisions.jsonl"

    main(["decision-log", "--output", str(output)])

    [line] = [json.loads(line) for line in output.read_text().splitlines()]
    assert (line["event"], line["principal"], line["outcome"], line["reason"]) == (
        "decision",
        "agent-b",
        "deny",
        "undeclared-tool",
    )


# Arguments no record can carry: each tool refuses them as it refuses a missing
# argument, before policy, the checker or the database.
UNCARRIABLE = {
    "empty": "",
    "over-long": "a" * 65,
    "uppercase": "Parcel-Desk",
    "spaced": "parcel desk",
}


@pytest.mark.parametrize("value", UNCARRIABLE.values(), ids=UNCARRIABLE.keys())
async def test_an_argument_no_record_can_carry_is_refused_and_the_log_still_writes(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    value: str,
) -> None:
    operation_id = str(uuid4())
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        refused = [
            await call(app, "agent-a", "read_receipt", value),
            await call(app, "agent-a", "check_patch", value),
            await call(app, "agent-a", "publish_preview", value, operation_id="op-1"),
            await call(
                app, "agent-a", "publish_preview", "parcel-desk", operation_id=value
            ),
        ]
        # An operation ID as Latticevine mints it is carried.
        opened = await call(
            app, "agent-a", "publish_preview", "parcel-desk", operation_id=operation_id
        )

    assert [result.is_error for result in refused] == [True] * 4
    assert not opened.is_error
    assert runs(tmp_path) == ["pass"]
    [line] = await decision_log.lines(connections[0])
    assert isinstance(line, decision_log.Decision)
    assert (line.operation_id, line.outcome) == (operation_id, "review")


@pytest.mark.parametrize("revision", ["release 2", "2026-12-16T10:00:00Z", "v0.2+1"])
async def test_a_policy_revision_no_record_can_carry_blocks_and_the_log_still_writes(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    revision: str,
) -> None:
    engine, _, runners = connections
    config = configuration(tmp_path, uv_cache)
    async with (
        fake_opa("allow", "declared", revision) as opa,
        serving(config, (engine, opa, runners)) as app,
    ):
        refused = [
            await call(app, "agent-a", tool, "parcel-desk")
            for tool in ["read_receipt", "check_patch"]
        ]

    assert all(
        result.is_error and "blocked: policy-unavailable" in result.content[0].text
        for result in refused
    )
    assert runs(tmp_path) == []
    lines = await decision_log.lines(connections[0])
    assert [
        (line.outcome, line.reason, line.policy_revision)
        for line in lines
        if isinstance(line, decision_log.Decision)
    ] == [("error", "policy-unavailable", None)] * 2
