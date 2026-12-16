"""The decision log is written from committed rows: every decision and reviewer
action exactly once, nothing rolled back, operational errors apart from
denials, and only allowlisted fields, so nothing the agent wrote leaks."""

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import (
    SCRIPTED,
    Connections,
    as_role,
    call,
    configuration,
    serving,
    token,
)
from scripted_checker import SECRETS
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
    with secrets in the patch, the test output and the receipt."""
    receipt = [sys.executable, SCRIPTED, "secret-receipt"]
    secret = configuration(tmp_path, uv_cache, checker="secret", receipt=receipt)
    async with serving(secret, connections) as app:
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
    # The secrets did reach the database, and the gateway's answers.
    stored = database.execute(
        text("SELECT patch, test_summary FROM stored_copies")
    ).all()
    assert (SECRETS[0], SECRETS[1]) in [tuple(row) for row in stored]

    lines = await logged(connections)
    text_ = json.dumps(lines)

    for secret in [*SECRETS, "SECRET-", token("agent-a"), token("agent-b")]:
        assert secret.strip() not in text_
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
