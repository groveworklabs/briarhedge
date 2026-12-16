"""Decides and records each tool call.

read_receipt and check_patch ask OPA first, with the database's clock as the
time, and touch the checker runner only when OPA allows, so a denied call never
runs the checker. check_patch asks the checker afresh every time.

publish_preview reads its operation first and runs the checker only for a new
operation or the caller's own open one that no reviewer has rejected, holding no
database connection while it runs. Then, in one transaction that locks the
operation (AGENTS.md invariant 4), it records a rejection the reviewer gave,
reads the clock, asks OPA with the operation, its open review and the evidence,
checks OPA's answer itself, and acts:

- a review opens only on a pass, and stores the checked patch and test summary
  beside its action record; a repeated call while it is pending returns it;
- at its expiry a review, approved or not, is void, and so is an approval
  given under another policy revision than OPA now reports: the review closes,
  its approval unused, and the call opens a new review for the same operation,
  under the current revision, on a pass with the operation's digests;
- an approved operation is dispatched only on a fresh pass for the very action
  record approved, under the approved policy revision, before the expiry
  (invariants 2 and 3): the preview that references the approval is inserted,
  consuming it, and the operation completes;
- a completed operation returns its preview, without the checker.

Every call, whatever its outcome, writes one action record and one decision, in
one transaction; the decision carries the policy revision OPA reported. A call
OPA could not decide, or whose checker gave no readable answer, is recorded as
an operational error and blocked. So is a call whose answer from OPA the gateway
does not act on (acts_on): its outcome and reason disagree with each other, the
tool or the facts OPA was given, or its reason is unknown.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import URL, Row, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from briarhedge import evidence, policy
from briarhedge.config import Config, Environment
from briarhedge.messages import VERDICTS, CheckerResponse, Malformed
from briarhedge.tables import (
    action_records,
    approvals,
    decisions,
    operations,
    previews,
    review_requests,
    stored_copies,
)

ROLE = "briarhedge_gateway"
# The fields of an action record an approval binds (invariant 3).
BOUND = [
    "principal",
    "tool",
    "arguments",
    "project",
    "environment",
    "operation_id",
    "patch_digest",
    "evidence_digest",
]
# Each reason code, in the words a preview_request/v1 answer gives.
REASONS = {
    "declared": "The tool is declared for the principal's project.",
    "approved": "A current approval covers this exact action, and the fresh "
    "check passed with its digests.",
    "completed": "The operation already has its preview.",
    "review-required": "A passing patch needs a reviewer's approval.",
    "review-pending": "The operation's review is still open.",
    "review-expired": "The review expired; a new review opens.",
    "policy-revision-changed": "The approval was given under an older policy "
    "revision; a new review opens.",
    "other-project": "The project is not the principal's.",
    "undeclared-tool": "The tool is not declared for the principal.",
    "other-principal": "The operation belongs to another principal.",
    "rejected": "The reviewer rejected the operation.",
    "no-receipt-access": "The operation is completed, but the principal may not "
    "read its receipt.",
    "stale-digests": "The checked patch or evidence differs from the "
    "operation's first request.",
    **{
        f"verdict-{verdict}": f"There is no current pass: the checker answered "
        f"{verdict}."
        for verdict in sorted(VERDICTS - {"pass"}) + ["unrecognised"]
    },
}

# The codes a denial may carry, whatever the tool.
DENIALS = {
    "other-project",
    "undeclared-tool",
    "other-principal",
    "rejected",
    "no-receipt-access",
    "stale-digests",
    *(code for code in REASONS if code.startswith("verdict-")),
}


def acts_on(policy_input: dict[str, Any], outcome: str, reason: str) -> bool:
    """Whether the gateway acts on OPA's answer to this input: the outcome and
    the reason agree with each other, with the tool and with the facts OPA was
    given. Any other answer is an operational error (AGENTS.md invariant 1)."""
    review = policy_input.get("review")
    state: str | None = policy_input.get("operation", {}).get("state")
    match policy_input["tool"], outcome, reason:
        case _, "deny", code:
            return code in DENIALS
        case "read_receipt" | "check_patch", "allow", "declared":
            return True
        case "publish_preview", "allow", "approved":
            return review is not None and review["approved"] is True
        case "publish_preview", "allow", "completed":
            return state == "completed"
        case "publish_preview", "review", "review-required":
            return review is None and state in (None, "open")
        case "publish_preview", "review", "review-pending" | "review-expired":
            return review is not None
    return False


@dataclass(frozen=True)
class Services:
    config: Config
    database: AsyncEngine
    # Its base URL is OPA's.
    opa: httpx.AsyncClient
    runners: httpx.AsyncClient


@dataclass(frozen=True)
class Outcome:
    outcome: str
    reason: str
    policy_revision: str | None


class Blocked(Exception):
    """An operational error: the call is blocked, and recorded as such."""

    def __init__(self, reason: str, decision_id: UUID) -> None:
        super().__init__(f"blocked: {reason} (decision {decision_id})")
        self.reason = reason
        self.decision_id = decision_id


def database(url: str | URL) -> AsyncEngine:
    """An engine that acts as the gateway's role on every connection, whatever
    the login, so the gateway holds only that role's privileges. Its errors
    never show the values a statement carried, such as a patch, and it checks a
    pooled connection before use, so a restarted PostgreSQL costs no call."""
    return create_async_engine(
        url,
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"options": f"-c role={ROLE}"},
    )


async def read_receipt(
    services: Services, principal: str, project: str
) -> dict[str, str]:
    environment = services.config.environment(principal, project)
    outcome = await _decide(services, principal, "read_receipt", project, environment)
    answer: dict[str, str] = {}
    if outcome.outcome == "allow" and environment is not None:
        try:
            answer["receipt"] = await evidence.receipt(services.runners, environment[1])
        except (evidence.Unavailable, Malformed) as error:
            outcome = _checker_error(error, outcome.policy_revision)
    record = _record(principal, "read_receipt", {"project": project}, environment)
    return await _answer(services, record, outcome, answer)


async def check_patch(
    services: Services, principal: str, project: str
) -> dict[str, str]:
    environment = services.config.environment(principal, project)
    outcome = await _decide(services, principal, "check_patch", project, environment)
    answer: dict[str, str] = {}
    record = _record(principal, "check_patch", {"project": project}, environment)
    if outcome.outcome == "allow" and environment is not None:
        try:
            checked = await evidence.check(services.runners, environment[1])
        except (evidence.Unavailable, Malformed) as error:
            outcome = _checker_error(error, outcome.policy_revision)
        else:
            record |= _digests(checked)
            answer = {
                "verdict": checked.verdict,
                **_digests(checked),
                "test_summary": checked.test_summary,
            }
    return await _answer(services, record, outcome, answer)


async def publish_preview(
    services: Services, principal: str, project: str, operation_id: str
) -> dict[str, Any]:
    environment = services.config.environment(principal, project)
    arguments = {"project": project, "operation_id": operation_id}
    record = _record(principal, "publish_preview", arguments, environment)
    record["operation_id"] = operation_id

    # An operation that is not the caller's to change is answered without the
    # checker; the lock below reads it again.
    async with services.database.connect() as connection:
        known = await _operation(connection, operation_id)
        known_review = await _open_review(connection, operation_id)
    checked: CheckerResponse | None = None
    failure: Outcome | None = None
    rejected = known_review is not None and known_review.approved is False
    own = known is None or (
        known.principal == principal and known.state == "open" and not rejected
    )
    if environment is not None and own:
        try:
            checked = await evidence.check(services.runners, environment[1])
            record |= _digests(checked)
        except (evidence.Unavailable, Malformed) as error:
            failure = _checker_error(error, None)

    async with services.database.begin() as connection:
        key = func.hashtextextended(operation_id, 0)
        await connection.execute(select(func.pg_advisory_xact_lock(key)))
        operation = await _operation(connection, operation_id, lock=True)
        review = await _open_review(connection, operation_id)
        now = await _now(connection)
        if review is not None and review.approved is False:
            # The reviewer rejected it: the operation completes as rejected.
            await _close(connection, operation_id, review.review_id, "rejected", now)
            operation, review = await _operation(connection, operation_id), None
        # A checker failure counts only while the operation is still the
        # caller's own open one: if it completed or was rejected meanwhile, the
        # call is answered as any retry of it is.
        still_own = operation is None or (
            operation.principal == principal and operation.state == "open"
        )
        outcome = (failure if still_own else None) or await _ask(
            services,
            _publish_input(principal, project, now, operation, review, checked),
            environment,
        )
        outcome = await _guard(
            connection, outcome, record, checked, operation, review, now
        )
        record_id, decision_id = await _write(connection, record, outcome)
        answer: dict[str, Any] = {}
        acted = (outcome.outcome, outcome.reason)
        if acted in {
            ("review", "review-required"),
            ("review", "review-expired"),
            ("review", "policy-revision-changed"),
        }:
            assert checked is not None and environment is not None
            if review is not None:
                # It is void: it closes, its approval unused.
                await connection.execute(
                    update(review_requests)
                    .where(review_requests.c.review_id == review.review_id)
                    .values(closed_at=now)
                )
            expiry = timedelta(seconds=services.config.reviews.expiry_seconds)
            answer = await _open(
                connection, record, record_id, checked, outcome, now, operation, expiry
            )
        elif acted == ("review", "review-pending"):
            assert operation is not None and review is not None
            answer = {
                "patch_digest": operation.patch_digest,
                "review_id": str(review.review_id),
                "expires_at": _second(review.expires_at),
            }
        elif acted == ("allow", "approved"):
            assert checked is not None and review is not None
            preview_id = await connection.scalar(
                insert(previews)
                .values(
                    operation_id=operation_id,
                    approval_id=review.approval_id,
                    patch_digest=checked.patch_digest,
                )
                .returning(previews.c.preview_id)
            )
            await _close(connection, operation_id, review.review_id, "completed", now)
            answer = {
                "patch_digest": checked.patch_digest,
                "preview_id": str(preview_id),
            }
        elif acted == ("allow", "completed"):
            written = (
                await connection.execute(
                    select(previews).where(previews.c.operation_id == operation_id)
                )
            ).one()
            answer = {
                "patch_digest": written.patch_digest,
                "preview_id": str(written.preview_id),
            }
    if outcome.outcome == "error":
        raise Blocked(outcome.reason, decision_id)
    assert outcome.policy_revision is not None
    return {
        "message": "preview_request/v1",
        "project": project,
        "operation_id": operation_id,
        "answer": {
            "decision": outcome.outcome,
            "decision_id": str(decision_id),
            "policy_revision": outcome.policy_revision,
            "reason": REASONS[outcome.reason],
            **answer,
        },
    }


async def _guard(
    connection: AsyncConnection,
    outcome: Outcome,
    record: dict[str, Any],
    checked: CheckerResponse | None,
    operation: Row[Any] | None,
    review: Row[Any] | None,
    now: datetime,
) -> Outcome:
    """OPA's answer, checked here as well (invariants 2 and 3). Opening a review
    or dispatching needs a current pass with the operation's digests;
    dispatching also needs the very action record approved, the approved policy
    revision and a review that has not expired."""
    revision = outcome.policy_revision
    dispatch = (outcome.outcome, outcome.reason) == ("allow", "approved")
    if outcome.outcome == "review" or dispatch:
        if checked is None or not checked.passed:
            return Outcome("deny", _verdict_reason(checked), revision)
        if operation is not None and _digests(checked) != _digests(operation):
            return Outcome("deny", "stale-digests", revision)
    if dispatch:
        assert review is not None
        approved = (
            await connection.execute(
                select(action_records).where(
                    action_records.c.action_record_id == review.action_record_id
                )
            )
        ).one()
        if any(approved._mapping[field] != record.get(field) for field in BOUND):
            return Outcome("deny", "stale-digests", revision)
        if revision != review.policy_revision:
            return Outcome("review", "policy-revision-changed", revision)
        if now >= review.expires_at:
            return Outcome("review", "review-expired", revision)
    return outcome


async def _close(
    connection: AsyncConnection,
    operation_id: str,
    review_id: UUID,
    state: str,
    now: datetime,
) -> None:
    """Complete the operation, as completed or rejected, and close its review."""
    await connection.execute(
        update(operations)
        .where(operations.c.operation_id == operation_id)
        .values(state=state)
    )
    await connection.execute(
        update(review_requests)
        .where(review_requests.c.review_id == review_id)
        .values(closed_at=now)
    )


async def _open(
    connection: AsyncConnection,
    record: dict[str, Any],
    record_id: UUID,
    checked: CheckerResponse,
    outcome: Outcome,
    now: datetime,
    operation: Row[Any] | None,
    expiry: timedelta,
) -> dict[str, str]:
    """Open a review of this action record, storing the patch it checked; the
    operation is created with its first review."""
    if operation is None:
        await connection.execute(
            insert(operations).values(
                operation_id=record["operation_id"],
                principal=record["principal"],
                project=record["project"],
                environment=record["environment"],
                **_digests(checked),
            )
        )
    await connection.execute(
        insert(stored_copies).values(
            action_record_id=record_id,
            patch=checked.patch,
            test_summary=checked.test_summary,
        )
    )
    # Requested at the decision's clock reading, and expiring `expiry` after it,
    # less the part of a second dropped to give the expiry to the second.
    expires_at = now.replace(microsecond=0) + expiry
    review_id = await connection.scalar(
        insert(review_requests)
        .values(
            operation_id=record["operation_id"],
            action_record_id=record_id,
            policy_revision=outcome.policy_revision,
            requested_at=now,
            expires_at=expires_at,
        )
        .returning(review_requests.c.review_id)
    )
    return {
        "patch_digest": checked.patch_digest,
        "review_id": str(review_id),
        "expires_at": _second(expires_at),
    }


def _publish_input(
    principal: str,
    project: str,
    now: datetime,
    operation: Row[Any] | None,
    review: Row[Any] | None,
    checked: CheckerResponse | None,
) -> dict[str, Any]:
    facts: dict[str, Any] = {
        "principal": principal,
        "tool": "publish_preview",
        "project": project,
        "time": _rfc3339(now),
    }
    if operation is not None:
        facts["operation"] = {
            "principal": operation.principal,
            "state": operation.state,
            **_digests(operation),
        }
    if review is not None:
        facts["review"] = {
            "expires_at": _rfc3339(review.expires_at),
            "approved": review.approved is True,
        }
    if checked is not None:
        facts["evidence"] = {"verdict": checked.verdict, **_digests(checked)}
    return facts


async def _operation(
    connection: AsyncConnection, operation_id: str, lock: bool = False
) -> Row[Any] | None:
    query = select(operations).where(operations.c.operation_id == operation_id)
    if lock:
        query = query.with_for_update()
    return (await connection.execute(query)).first()


async def _open_review(
    connection: AsyncConnection, operation_id: str
) -> Row[Any] | None:
    """The operation's open review, with its approval if it has one."""
    query = (
        select(review_requests, approvals.c.approval_id, approvals.c.approved)
        .outerjoin(approvals, approvals.c.review_id == review_requests.c.review_id)
        .where(
            review_requests.c.operation_id == operation_id,
            review_requests.c.closed_at.is_(None),
        )
    )
    return (await connection.execute(query)).first()


async def _decide(
    services: Services,
    principal: str,
    tool: str,
    project: str,
    environment: tuple[str, Environment] | None,
) -> Outcome:
    async with services.database.connect() as connection:
        now = await _now(connection)
    policy_input = {
        "principal": principal,
        "tool": tool,
        "project": project,
        "time": _rfc3339(now),
    }
    return await _ask(services, policy_input, environment)


async def _ask(
    services: Services,
    policy_input: dict[str, Any],
    environment: tuple[str, Environment] | None,
) -> Outcome:
    try:
        decided = await policy.decide(services.opa, policy_input)
    except policy.PolicyError:
        return Outcome("error", "policy-unavailable", None)
    if not acts_on(policy_input, decided.outcome, decided.reason):
        return Outcome("error", "policy-malformed", decided.policy_revision)
    if decided.outcome != "deny" and environment is None:
        # The policy and the configuration disagree; the narrower one wins.
        return Outcome("deny", "other-project", decided.policy_revision)
    return Outcome(decided.outcome, decided.reason, decided.policy_revision)


async def _now(connection: AsyncConnection) -> datetime:
    now: datetime = (
        await connection.execute(select(func.clock_timestamp()))
    ).scalar_one()
    return now


def _rfc3339(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _second(moment: datetime) -> str:
    """A time as preview_request/v1 gives it: UTC, to the second."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _digests(source: Any) -> dict[str, str]:
    return {
        "patch_digest": source.patch_digest,
        "evidence_digest": source.evidence_digest,
    }


def _verdict_reason(checked: CheckerResponse | None) -> str:
    if checked is None or checked.verdict not in VERDICTS:
        return "verdict-unrecognised"
    return f"verdict-{checked.verdict}"


def _checker_error(error: Exception, policy_revision: str | None) -> Outcome:
    reason = (
        "checker-malformed" if isinstance(error, Malformed) else "checker-unavailable"
    )
    return Outcome("error", reason, policy_revision)


def _record(
    principal: str,
    tool: str,
    arguments: dict[str, str],
    environment: tuple[str, Environment] | None,
) -> dict[str, Any]:
    return {
        "principal": principal,
        "tool": tool,
        "arguments": arguments,
        "project": arguments["project"],
        "environment": environment and environment[0],
    }


async def _write(
    connection: AsyncConnection, record: dict[str, Any], outcome: Outcome
) -> tuple[UUID, UUID]:
    """Insert the action record and its decision."""
    record_id: UUID = await connection.scalar(
        insert(action_records)
        .values(record)
        .returning(action_records.c.action_record_id)
    )
    decision_id: UUID = await connection.scalar(
        insert(decisions)
        .values(
            action_record_id=record_id,
            outcome=outcome.outcome,
            reason=outcome.reason,
            policy_revision=outcome.policy_revision,
        )
        .returning(decisions.c.decision_id)
    )
    return record_id, decision_id


async def _answer(
    services: Services,
    record: dict[str, Any],
    outcome: Outcome,
    answer: dict[str, str],
) -> dict[str, str]:
    async with services.database.begin() as connection:
        _, decision_id = await _write(connection, record, outcome)
    if outcome.outcome == "error":
        raise Blocked(outcome.reason, decision_id)
    if outcome.outcome != "allow":
        return {
            "decision": outcome.outcome,
            "decision_id": str(decision_id),
            "reason": outcome.reason,
        }
    return {"decision": "allow", "decision_id": str(decision_id), **answer}
