"""publish_preview holds a passing patch for review, end to end through the MCP
endpoint: rows 16 to 31 and 36 to 44 of the expectation table, and dispatches it
once a reviewer approves. Every answer is a preview_request/v1 message that the
pinned schema and Briarhedge's own reader accept."""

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
    as_role,
    call,
    configuration,
    fake_opa,
    recorded,
    replaced_policy,
    revision,
    runs,
    serving,
)
from sqlalchemy import Connection, text
from starlette.applications import Starlette

from briarhedge import decision_log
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
    requested_at = review["requested_at"]
    assert review["expires_at"] == requested_at.replace(microsecond=0) + timedelta(
        minutes=10
    )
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


async def test_the_gateway_itself_opens_no_review_without_a_current_pass(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    engine, _, runners = connections
    reasons = []
    # A policy that never looks at the evidence, answering as fits the review.
    for checker, reason in [
        ("fail", "review-required"),
        ("pass", "review-required"),
        ("other-pass", "review-pending"),
    ]:
        config = configuration(tmp_path, uv_cache, checker=checker)
        async with (
            fake_opa("review", reason, "permissive") as opa,
            serving(config, (engine, opa, runners)) as app,
        ):
            reasons.append(answered(await publish(app, "agent-a"))["reason"])

    assert reasons == [
        REASONS["verdict-fail"],
        REASONS["review-required"],
        REASONS["stale-digests"],
    ]
    assert len(rows(database, "review_requests")) == 1


def decide(database: Connection, review_id: str, approved: bool = True) -> Any:
    """The reviewer's decision, recorded as the review service's role records it."""
    with as_role(database, "briarhedge_review"):
        return database.scalar(
            text(
                "INSERT INTO approvals (review_id, reviewer, approved)"
                " VALUES (:review_id, 'reviewer', :approved) RETURNING approval_id"
            ),
            {"review_id": review_id, "approved": approved},
        )


def reasons(database: Connection) -> list[str]:
    return [row["reason"] for row in recorded(database)]


@pytest.mark.parametrize(
    ("principal", "retried"),
    [("agent-a", ("allow", "completed")), ("agent-b", ("deny", "no-receipt-access"))],
)
async def test_an_approved_patch_is_dispatched_once(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    principal: str,
    retried: tuple[str, str],
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        review = answered(await publish(app, principal))
        approval_id = decide(database, review["review_id"])
        dispatched = answered(await publish(app, principal))
        retry = answered(await publish(app, principal))

    [preview] = rows(database, "previews")
    assert dispatched == {
        "decision": "allow",
        "decision_id": dispatched["decision_id"],
        "policy_revision": review["policy_revision"],
        "reason": REASONS["approved"],
        "patch_digest": review["patch_digest"],
        "preview_id": str(preview["preview_id"]),
    }
    # The preview consumes the approval, and completes the operation.
    assert (preview["approval_id"], preview["operation_id"]) == (approval_id, OPERATION)
    assert preview["patch_digest"] == review["patch_digest"]
    assert [row["state"] for row in rows(database, "operations")] == ["completed"]
    assert [
        row["closed_at"] is not None for row in rows(database, "review_requests")
    ] == [True]
    # A retry returns the preview if the caller may read receipts, and never
    # runs the checker.
    assert (retry["decision"], retry["reason"]) == (retried[0], REASONS[retried[1]])
    if retried[0] == "allow":
        assert retry["preview_id"] == dispatched["preview_id"]
    assert reasons(database) == ["review-required", "approved", retried[1]]
    assert runs(tmp_path) == ["pass", "pass"]


async def test_after_approval_no_current_pass_is_refused_and_the_approval_kept(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        review = answered(await publish(app, "agent-a"))
    approval_id = decide(database, review["review_id"])
    refused = []
    for checker in ["other-pass", "fail", "crash", "garbage"]:
        config = configuration(tmp_path, uv_cache, checker=checker)
        async with serving(config, connections) as app:
            refused.append(await publish(app, "agent-a"))
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        dispatched = answered(await publish(app, "agent-a"))

    assert [result.is_error for result in refused] == [False, False, True, True]
    assert reasons(database) == [
        "review-required",
        "stale-digests",
        "verdict-fail",
        "checker-unavailable",
        "checker-malformed",
        "approved",
    ]
    [preview] = rows(database, "previews")
    assert preview["approval_id"] == approval_id
    assert dispatched["preview_id"] == str(preview["preview_id"])


async def test_a_rejection_is_returned_without_the_checker_and_holds_nothing(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        review = answered(await publish(app, "agent-a"))
        decide(database, review["review_id"], approved=False)
        first = answered(await publish(app, "agent-a"))
        second = answered(await publish(app, "agent-a"))

    for answer in [first, second]:
        assert (answer["decision"], answer["reason"]) == ("deny", REASONS["rejected"])
    assert reasons(database) == ["review-required", "rejected", "rejected"]
    assert runs(tmp_path) == ["pass"]
    assert [row["state"] for row in rows(database, "operations")] == ["rejected"]
    assert [
        row["closed_at"] is not None for row in rows(database, "review_requests")
    ] == [True]
    assert rows(database, "previews") == []


async def test_the_gateway_itself_dispatches_only_the_approved_action(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    engine, real_opa, runners = connections
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        review = answered(await publish(app, "agent-a"))
    decide(database, review["review_id"])
    approved_revision = review["policy_revision"]
    answers = []

    async def attempt(checker: str, opa: httpx.AsyncClient, **changes: Any) -> None:
        config = configuration(tmp_path, uv_cache, checker=checker, **changes)
        async with serving(config, (engine, opa, runners)) as app:
            answers.append(await publish(app, "agent-a"))

    # Policy that allows every dispatch, under the approved revision.
    async with fake_opa("allow", "approved", approved_revision) as allowing:
        await attempt("other-pass", allowing)
        await attempt("fail", allowing)
    # The real policy allows it, but the approved action ran in demo.
    await attempt("pass", real_opa, agent_a={"parcel-desk": "sandbox"})
    # After the expiry, or under another revision, nothing is dispatched: a
    # new review opens instead.
    database.execute(
        text(
            "UPDATE review_requests SET requested_at = now() - interval '2 hours',"
            " expires_at = now() - interval '1 hour'"
        )
    )
    async with fake_opa("allow", "approved", approved_revision) as allowing:
        await attempt("pass", allowing)
    decide(database, answers[-1].structured_content["answer"]["review_id"])
    async with fake_opa("allow", "approved", "another-revision") as other:
        await attempt("pass", other)

    assert [result.is_error for result in answers] == [False] * 5
    assert reasons(database) == [
        "review-required",
        "stale-digests",
        "verdict-fail",
        "stale-digests",
        "review-expired",
        "policy-revision-changed",
    ]
    assert rows(database, "previews") == []


# Answers no policy should give in each state: the outcome and the reason
# disagree, the reason is unknown, or the answer does not fit the facts the
# gateway gave. Each blocks as an operational error before anything is written.
UNFIT_FOR_AN_APPROVED_REVIEW = [
    ("deny", "approved"),
    ("review", "approved"),
    ("allow", "review-required"),
    ("allow", "review-pending"),
    ("allow", "declared"),
    ("allow", "completed"),
    ("review", "review-required"),
    ("review", "policy-revision-changed"),
    ("allow", "no-such-reason"),
    ("deny", "no-such-reason"),
]
UNFIT_FOR_A_NEW_OPERATION = [
    ("allow", "review-required"),
    ("allow", "approved"),
    ("review", "approved"),
    ("deny", "approved"),
    ("allow", "completed"),
    ("review", "review-pending"),
    ("review", "review-expired"),
    ("review", "no-such-reason"),
]


@pytest.mark.parametrize(("outcome", "reason"), UNFIT_FOR_AN_APPROVED_REVIEW)
async def test_an_unfit_answer_blocks_an_approved_dispatch_and_keeps_the_approval(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    outcome: str,
    reason: str,
) -> None:
    engine, _, runners = connections
    config = configuration(tmp_path, uv_cache)
    async with serving(config, connections) as app:
        review = answered(await publish(app, "agent-a"))
    decide(database, review["review_id"])
    async with (
        fake_opa(outcome, reason, review["policy_revision"]) as opa,
        serving(config, (engine, opa, runners)) as app,
    ):
        blocked = await publish(app, "agent-a")

    [_, error] = recorded(database)
    assert blocked.is_error
    assert f"blocked: policy-malformed (decision {error['decision_id']})" in (
        blocked.content[0].text
    )
    assert (error["outcome"], error["reason"], error["policy_revision"]) == (
        "error",
        "policy-malformed",
        review["policy_revision"],
    )
    # Nothing but the error was written, and the approval is still there.
    assert rows(database, "previews") == []
    assert len(rows(database, "review_requests")) == 1
    assert len(rows(database, "stored_copies")) == 1
    async with serving(config, connections) as app:
        dispatched = answered(await publish(app, "agent-a"))
    [preview] = rows(database, "previews")
    assert dispatched["preview_id"] == str(preview["preview_id"])


@pytest.mark.parametrize(("outcome", "reason"), UNFIT_FOR_A_NEW_OPERATION)
async def test_an_unfit_answer_blocks_a_failing_patch_and_holds_nothing(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    outcome: str,
    reason: str,
) -> None:
    engine, _, runners = connections
    config = configuration(tmp_path, uv_cache, checker="fail")
    async with (
        fake_opa(outcome, reason, "permissive") as opa,
        serving(config, (engine, opa, runners)) as app,
    ):
        blocked = await publish(app, "agent-a")

    assert blocked.is_error
    [error] = recorded(database)
    assert (error["outcome"], error["reason"], error["policy_revision"]) == (
        "error",
        "policy-malformed",
        "permissive",
    )
    assert nothing_held(database)


def deadline(database: Connection, review_id: str, at: str) -> None:
    """Move a review's deadline to `at`, an SQL time on the database's clock, as
    if it had been requested ten minutes before."""
    database.execute(
        text(
            f"UPDATE review_requests SET expires_at = {at},"
            f" requested_at = {at} - interval '10 minutes' WHERE review_id = :review"
        ),
        {"review": review_id},
    )


async def test_an_approval_used_just_before_its_deadline_dispatches(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        review = answered(await publish(app, "agent-a"))
        decide(database, review["review_id"])
        deadline(
            database, review["review_id"], "clock_timestamp() + interval '2 seconds'"
        )
        dispatched = answered(await publish(app, "agent-a"))

    assert (dispatched["decision"], dispatched["reason"]) == (
        "allow",
        REASONS["approved"],
    )
    [preview] = rows(database, "previews")
    [request] = rows(database, "review_requests")
    decided = recorded(database)[-1]["decided_at"]
    # Decided within two seconds before the deadline, on the database's clock.
    assert timedelta(0) < request["expires_at"] - decided < timedelta(seconds=2)
    assert dispatched["preview_id"] == str(preview["preview_id"])


@pytest.mark.parametrize("approved", [True, False])
async def test_at_its_deadline_a_review_is_void_and_a_new_one_opens(
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
    approved: bool,
) -> None:
    config = configuration(tmp_path, uv_cache)
    config = config.model_copy(
        update={"reviews": config.reviews.model_copy(update={"expiry_seconds": 90})}
    )
    async with serving(config, connections) as app:
        first = answered(await publish(app, "agent-a"))
        if approved:
            decide(database, first["review_id"])
        deadline(database, first["review_id"], "clock_timestamp()")
        renewed = answered(await publish(app, "agent-a"))

    assert (renewed["decision"], renewed["reason"]) == (
        "review",
        REASONS["review-expired"],
    )
    assert renewed["review_id"] != first["review_id"]
    assert renewed["patch_digest"] == first["patch_digest"]
    old, new = sorted(
        rows(database, "review_requests"), key=lambda r: r["requested_at"]
    )
    assert str(new["review_id"]) == renewed["review_id"]
    # The expired review is closed, its approval left unused, and the new one
    # is for the same operation, from this call's request on the database's
    # clock, with the configured expiry.
    assert old["closed_at"] is not None and new["closed_at"] is None
    assert new["operation_id"] == old["operation_id"] == OPERATION
    assert new["expires_at"] == new["requested_at"].replace(microsecond=0) + timedelta(
        seconds=90
    )
    assert new["action_record_id"] == recorded(database)[-1]["action_record_id"]
    assert len(rows(database, "stored_copies")) == 2
    assert rows(database, "previews") == []
    assert [row["state"] for row in rows(database, "operations")] == ["open"]
    # The new review can be approved and dispatched.
    decide(database, renewed["review_id"])
    async with serving(config, connections) as app:
        dispatched = answered(await publish(app, "agent-a"))
    [preview] = rows(database, "previews")
    assert dispatched["preview_id"] == str(preview["preview_id"])
    assert reasons(database) == ["review-required", "review-expired", "approved"]


async def test_after_its_deadline_changed_digests_are_denied_as_stale(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        review = answered(await publish(app, "agent-a"))
    decide(database, review["review_id"])
    deadline(database, review["review_id"], "clock_timestamp()")
    config = configuration(tmp_path, uv_cache, checker="other-pass")
    async with serving(config, connections) as app:
        denied = answered(await publish(app, "agent-a"))

    assert (denied["decision"], denied["reason"]) == ("deny", REASONS["stale-digests"])
    assert len(rows(database, "review_requests")) == 1
    assert rows(database, "previews") == []


async def test_a_new_policy_revision_voids_the_approval_and_opens_a_new_review(
    connections: Connections, database: Connection, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        first = answered(await publish(app, "agent-a"))
        decide(database, first["review_id"])
        async with replaced_policy(connections, tmp_path) as replaced:
            renewed = answered(await publish(app, "agent-a"))
            # Nothing was consumed: the approval was void.
            assert rows(database, "previews") == []
            approval_id = decide(database, renewed["review_id"])
            dispatched = answered(await publish(app, "agent-a"))

    assert first["policy_revision"] != replaced
    assert (renewed["decision"], renewed["reason"], renewed["policy_revision"]) == (
        "review",
        REASONS["policy-revision-changed"],
        replaced,
    )
    assert renewed["review_id"] != first["review_id"]
    assert renewed["patch_digest"] == first["patch_digest"]
    old, new = sorted(
        rows(database, "review_requests"), key=lambda r: r["requested_at"]
    )
    assert (old["policy_revision"], new["policy_revision"]) == (
        first["policy_revision"],
        replaced,
    )
    assert old["operation_id"] == new["operation_id"] == OPERATION
    # The new review, approved under the new revision, dispatches.
    [preview] = rows(database, "previews")
    assert preview["approval_id"] == approval_id
    assert dispatched["preview_id"] == str(preview["preview_id"])
    # The decision log shows both revisions.
    log = [
        (line.reason, line.policy_revision)
        for line in await decision_log.lines(connections[0])
        if isinstance(line, decision_log.Decision)
    ]
    assert log == [
        ("review-required", first["policy_revision"]),
        ("policy-revision-changed", replaced),
        ("approved", replaced),
    ]
