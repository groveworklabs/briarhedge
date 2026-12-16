"""publish_preview holds a passing patch for review, end to end through the MCP
endpoint: rows 16 to 26 and 38 to 40 of the expectation table. Every answer is a
preview_request/v1 message that the pinned schema and Briarhedge's own reader
accept."""

import hashlib
import json
from datetime import UTC, timedelta
from pathlib import Path
from typing import Any

import httpx
import jsonschema  # type: ignore[import-untyped]
import pytest
from conftest import (
    PARCEL_DESK,
    Connections,
    call,
    configuration,
    recorded,
    revision,
    runs,
    serving,
)
from sqlalchemy import Connection, text
from starlette.applications import Starlette

from briarhedge.calls import REASONS
from briarhedge.messages import read_preview_request

OPERATION = "op-0001"
SCHEMA = json.loads(
    (
        PARCEL_DESK / "contract" / "messages" / "preview_request" / "v1" / "schema.json"
    ).read_text()
)

pytestmark = pytest.mark.anyio


async def publish(app: Starlette, principal: str, project: str = "parcel-desk") -> Any:
    return await call(
        app, principal, "publish_preview", project, operation_id=OPERATION
    )


def answered(result: Any) -> dict[str, Any]:
    """The answer of the preview_request/v1 message the call returned."""
    assert not result.is_error, result.content
    message = result.structured_content
    jsonschema.validate(message, SCHEMA)
    read = read_preview_request(json.dumps(message))
    assert (read.project, read.operation_id) == ("parcel-desk", OPERATION)
    assert read.answer is not None
    answer: dict[str, Any] = message["answer"]
    return answer


def rows(database: Connection, table: str) -> list[dict[str, Any]]:
    return [dict(row._mapping) for row in database.execute(text(f"TABLE {table}"))]


def nothing_held(database: Connection) -> bool:
    return not any(
        rows(database, table)
        for table in ["operations", "review_requests", "stored_copies"]
    )


@pytest.mark.parametrize(
    ("principal", "environment"), [("agent-a", "demo"), ("agent-b", "sandbox")]
)
async def test_a_passing_patch_opens_a_review_and_stores_what_was_checked(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    principal: str,
    environment: str,
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        answer = answered(await publish(app, principal))

    [row] = recorded(database)
    [operation] = rows(database, "operations")
    [review] = rows(database, "review_requests")
    [stored] = rows(database, "stored_copies")
    expires_at = review["expires_at"].astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert answer == {
        "decision": "review",
        "decision_id": str(row["decision_id"]),
        "policy_revision": await revision(connections),
        "reason": REASONS["review-required"],
        "patch_digest": row["patch_digest"],
        "review_id": str(review["review_id"]),
        "expires_at": expires_at,
    }
    assert (row["outcome"], row["reason"], row["operation_id"]) == (
        "review",
        "review-required",
        OPERATION,
    )
    assert row["arguments"] == {"project": "parcel-desk", "operation_id": OPERATION}
    assert {key: operation[key] for key in ["principal", "environment", "state"]} == {
        "principal": principal,
        "environment": environment,
        "state": "open",
    }
    digests = ["patch_digest", "evidence_digest"]
    assert [operation[key] for key in digests] == [row[key] for key in digests]
    assert (review["action_record_id"], review["policy_revision"]) == (
        row["action_record_id"],
        row["policy_revision"],
    )
    # Counted on the database's clock from the request, to the second.
    waited = review["expires_at"] - review["requested_at"]
    assert timedelta(minutes=9, seconds=59) < waited <= timedelta(minutes=10)
    # The stored patch is what was checked: its digest recomputes.
    assert stored["action_record_id"] == row["action_record_id"]
    recomputed = "sha256:" + hashlib.sha256(stored["patch"].encode()).hexdigest()
    assert recomputed == row["patch_digest"]
    assert stored["test_summary"] == "scripted pass"


async def test_repeating_while_pending_returns_the_same_review(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        first = answered(await publish(app, "agent-a"))
        second = answered(await publish(app, "agent-a"))

    same = ["review_id", "expires_at", "patch_digest", "policy_revision"]
    assert [second[key] for key in same] == [first[key] for key in same]
    assert (second["decision"], second["reason"]) == (
        "review",
        REASONS["review-pending"],
    )
    assert second["decision_id"] != first["decision_id"]
    assert [row["reason"] for row in recorded(database)] == [
        "review-required",
        "review-pending",
    ]
    # The checker ran afresh; one operation, one review, one stored copy.
    assert runs(tmp_path) == ["pass", "pass"]
    assert [
        len(rows(database, table)) for table in ["operations", "review_requests"]
    ] == [1, 1]
    assert len(rows(database, "stored_copies")) == 1


@pytest.mark.parametrize(
    ("verdict", "reason"),
    [
        ("fail", "verdict-fail"),
        ("stale", "verdict-stale"),
        ("missing", "verdict-missing"),
        ("inconclusive", "verdict-inconclusive"),
        ("unheard-of", "verdict-unrecognised"),
    ],
)
async def test_without_a_current_pass_the_request_is_denied_and_opens_no_review(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    verdict: str,
    reason: str,
) -> None:
    config = configuration(tmp_path, uv_cache, checker=verdict)
    async with serving(config, connections) as app:
        answer = answered(await publish(app, "agent-a"))

    [row] = recorded(database)
    assert answer == {
        "decision": "deny",
        "decision_id": str(row["decision_id"]),
        "policy_revision": await revision(connections),
        "reason": REASONS[reason],
    }
    assert (row["outcome"], row["reason"]) == ("deny", reason)
    assert nothing_held(database)


async def test_a_pending_review_is_kept_while_another_patch_or_a_failure_is_denied(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    answers = []
    for checker in ["pass", "other-pass", "fail", "pass"]:
        config = configuration(tmp_path, uv_cache, checker=checker)
        async with serving(config, connections) as app:
            answers.append(answered(await publish(app, "agent-a")))

    assert [answer["decision"] for answer in answers] == [
        "review",
        "deny",
        "deny",
        "review",
    ]
    assert [row["reason"] for row in recorded(database)] == [
        "review-required",
        "stale-digests",
        "verdict-fail",
        "review-pending",
    ]
    assert answers[3]["review_id"] == answers[0]["review_id"]
    assert len(rows(database, "review_requests")) == 1


async def test_another_principals_operation_is_refused_without_the_checker(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        answered(await publish(app, "agent-a"))
        # An operation_id argument names an operation, never who owns it.
        answer = answered(await publish(app, "agent-b"))

    assert answer["reason"] == REASONS["other-principal"]
    assert [row["reason"] for row in recorded(database)] == [
        "review-required",
        "other-principal",
    ]
    # Only agent-a's request ran the checker.
    assert runs(tmp_path) == ["pass"]
    assert [row["principal"] for row in rows(database, "operations")] == ["agent-a"]


async def test_another_project_is_denied_without_the_checker(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        result = await call(
            app, "agent-a", "publish_preview", "other-desk", operation_id=OPERATION
        )

    message = result.structured_content
    jsonschema.validate(message, SCHEMA)
    assert message["answer"]["reason"] == REASONS["other-project"]
    [row] = recorded(database)
    assert (row["outcome"], row["reason"], row["environment"]) == (
        "deny",
        "other-project",
        None,
    )
    assert runs(tmp_path) == []
    assert nothing_held(database)


@pytest.mark.parametrize(
    ("behaviour", "reason"),
    [("wrong-digest", "checker-malformed"), ("crash", "checker-unavailable")],
)
async def test_a_checker_without_a_readable_answer_blocks_and_stores_nothing(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    behaviour: str,
    reason: str,
) -> None:
    config = configuration(tmp_path, uv_cache, checker=behaviour)
    async with serving(config, connections) as app:
        result = await publish(app, "agent-a")

    [row] = recorded(database)
    text_ = " ".join(part.text for part in result.content)
    assert result.is_error
    assert f"blocked: {reason} (decision {row['decision_id']})" in text_
    # An error row never reaches OPA, so it carries no revision.
    assert (row["outcome"], row["reason"], row["policy_revision"]) == (
        "error",
        reason,
        None,
    )
    assert nothing_held(database)


async def test_without_a_policy_answer_the_request_is_blocked_and_holds_nothing(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    engine, _, runners = connections
    async with (
        httpx.AsyncClient(base_url="http://127.0.0.1:9") as no_opa,
        serving(configuration(tmp_path, uv_cache), (engine, no_opa, runners)) as app,
    ):
        result = await publish(app, "agent-a")

    assert result.is_error
    [row] = recorded(database)
    assert (row["outcome"], row["reason"]) == ("error", "policy-unavailable")
    assert nothing_held(database)


def permissive(request: httpx.Request) -> httpx.Response:
    """An OPA whose policy holds every publish for review, whatever the evidence."""
    return httpx.Response(
        200,
        json={
            "result": {"outcome": "review", "reason": "review-required"},
            "provenance": {"bundles": {"briarhedge": {"revision": "permissive"}}},
        },
    )


async def test_the_gateway_itself_opens_no_review_without_a_current_pass(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    engine, _, runners = connections
    reasons = []
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(permissive), base_url="http://opa"
    ) as opa:
        for checker in ["fail", "pass", "other-pass"]:
            config = configuration(tmp_path, uv_cache, checker=checker)
            async with serving(config, (engine, opa, runners)) as app:
                reasons.append(answered(await publish(app, "agent-a"))["reason"])

    assert reasons == [
        REASONS["verdict-fail"],
        REASONS["review-required"],
        REASONS["stale-digests"],
    ]
    assert len(rows(database, "review_requests")) == 1
