"""The decision log: JSON Lines written from committed rows (AGENTS.md
invariant 11), one line per decision and one per reviewer action, in time order.

It reads one consistent snapshot, so a line appears exactly when its row
committed: nothing from a rolled-back transaction, nothing twice. Each line goes
through an allowlist, a closed model whose fields are identifiers, outcome and
reason codes, digests and times, each constrained to its shape. Patch text,
test output, checker messages and receipts have no field to go in.
"""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal, TextIO
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncEngine

from briarhedge.tables import (
    action_records,
    approvals,
    decisions,
    previews,
    review_requests,
)

Name = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]*$")]
Code = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z-]*$")]
Revision = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._-]+$")]
Digest = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
OperationId = Annotated[str, StringConstraints(min_length=1)]


class _Line(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Decision(_Line):
    event: Literal["decision"] = "decision"
    decision_id: UUID
    decided_at: AwareDatetime
    principal: Name
    tool: Name
    project: Name
    environment: Name | None
    operation_id: OperationId | None
    outcome: Literal["allow", "deny", "review", "error"]
    reason: Code
    policy_revision: Revision | None
    patch_digest: Digest | None
    evidence_digest: Digest | None
    # The review this call opened, and the preview it wrote or returned.
    review_id: UUID | None
    expires_at: AwareDatetime | None
    preview_id: UUID | None


class ReviewerAction(_Line):
    event: Literal["review"] = "review"
    approval_id: UUID
    review_id: UUID
    operation_id: OperationId
    reviewer: Name
    outcome: Literal["approved", "rejected"]
    decided_at: AwareDatetime


async def lines(engine: AsyncEngine) -> list[Decision | ReviewerAction]:
    """Every committed decision and reviewer action, in time order."""
    returns_preview = and_(
        previews.c.operation_id == action_records.c.operation_id,
        decisions.c.reason.in_(["approved", "completed"]),
    )
    decided = select(
        decisions.c.decision_id,
        decisions.c.decided_at,
        action_records.c.principal,
        action_records.c.tool,
        action_records.c.project,
        action_records.c.environment,
        action_records.c.operation_id,
        decisions.c.outcome,
        decisions.c.reason,
        decisions.c.policy_revision,
        action_records.c.patch_digest,
        action_records.c.evidence_digest,
        review_requests.c.review_id,
        review_requests.c.expires_at,
        previews.c.preview_id,
    ).select_from(
        decisions.join(
            action_records,
            action_records.c.action_record_id == decisions.c.action_record_id,
        )
        .outerjoin(
            review_requests,
            review_requests.c.action_record_id == action_records.c.action_record_id,
        )
        .outerjoin(previews, returns_preview)
    )
    reviewed = select(
        approvals.c.approval_id,
        approvals.c.review_id,
        review_requests.c.operation_id,
        approvals.c.reviewer,
        approvals.c.approved,
        approvals.c.decided_at,
    ).join(review_requests, review_requests.c.review_id == approvals.c.review_id)
    async with engine.connect() as connection:
        snapshot = await connection.execution_options(isolation_level="REPEATABLE READ")
        decided_rows = (await snapshot.execute(decided)).all()
        reviewed_rows = (await snapshot.execute(reviewed)).all()
    logged: list[Decision | ReviewerAction] = [
        Decision(**_utc(row._asdict())) for row in decided_rows
    ]
    logged += [
        ReviewerAction(
            approval_id=row.approval_id,
            review_id=row.review_id,
            operation_id=row.operation_id,
            reviewer=row.reviewer,
            outcome="approved" if row.approved else "rejected",
            decided_at=row.decided_at.astimezone(UTC),
        )
        for row in reviewed_rows
    ]
    return sorted(logged, key=lambda line: (line.decided_at, line.event))


async def write(engine: AsyncEngine, output: TextIO) -> int:
    """Write the log to output; returns the number of lines."""
    logged = await lines(engine)
    for line in logged:
        output.write(line.model_dump_json() + "\n")
    return len(logged)


def _utc(values: dict[str, Any]) -> dict[str, Any]:
    """Times in UTC, so each serialises ending in Z."""
    return {
        name: value.astimezone(UTC) if isinstance(value, datetime) else value
        for name, value in values.items()
    }
