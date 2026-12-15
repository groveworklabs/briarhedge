"""Briarhedge's tables, which `alembic check` compares with the migrations.

PostgreSQL is the only record. Times default to its clock. The roles and grants
that keep each table's writers apart live in the migrations, not here.
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    Table,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
    }
)


def _id(name: str) -> Column[object]:
    return Column(
        name, Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )


def _time(name: str) -> Column[object]:
    return Column(
        name,
        DateTime(timezone=True),
        nullable=False,
        server_default=text("clock_timestamp()"),
    )


def _digest(column: str) -> CheckConstraint:
    return CheckConstraint(f"{column} ~ '^sha256:[0-9a-f]{{64}}$'", name=column)


# One publish_preview operation. Its digests are those of its first request.
operations = Table(
    "operations",
    metadata,
    Column("operation_id", Text, primary_key=True),
    Column("principal", Text, nullable=False),
    Column("project", Text, nullable=False),
    Column("environment", Text, nullable=False),
    Column("patch_digest", Text, nullable=False),
    Column("evidence_digest", Text, nullable=False),
    Column("state", Text, nullable=False, server_default="open"),
    _time("created_at"),
    CheckConstraint("state IN ('open', 'completed', 'rejected')", name="state"),
    _digest("patch_digest"),
    _digest("evidence_digest"),
)

# The canonical record of one call, immutable once written. A denied call may
# name an operation that never exists, so operation_id has no foreign key.
action_records = Table(
    "action_records",
    metadata,
    _id("action_record_id"),
    Column("principal", Text, nullable=False),
    Column("tool", Text, nullable=False),
    Column("arguments", JSONB, nullable=False),
    Column("project", Text, nullable=False),
    Column("environment", Text),
    Column("operation_id", Text),
    Column("patch_digest", Text),
    Column("evidence_digest", Text),
    _time("recorded_at"),
    CheckConstraint(
        "tool IN ('read_receipt', 'check_patch', 'publish_preview')", name="tool"
    ),
    _digest("patch_digest"),
    _digest("evidence_digest"),
)

# The patch and test summary the checker returned, beside its action record.
stored_copies = Table(
    "stored_copies",
    metadata,
    Column(
        "action_record_id",
        Uuid,
        ForeignKey(action_records.c.action_record_id),
        primary_key=True,
    ),
    Column("patch", Text, nullable=False),
    Column("test_summary", Text, nullable=False),
    CheckConstraint("char_length(test_summary) <= 4096", name="test_summary"),
)

# One evaluation of one action record. An operational error is its own outcome,
# and may have no policy revision when OPA never answered.
decisions = Table(
    "decisions",
    metadata,
    _id("decision_id"),
    Column(
        "action_record_id",
        Uuid,
        ForeignKey(action_records.c.action_record_id),
        nullable=False,
        unique=True,
    ),
    Column("outcome", Text, nullable=False),
    Column("reason", Text, nullable=False),
    Column("policy_revision", Text),
    _time("decided_at"),
    CheckConstraint("outcome IN ('allow', 'deny', 'review', 'error')", name="outcome"),
)

# A review of one action record. It is open until closed_at is set, and an
# operation has at most one open review.
review_requests = Table(
    "review_requests",
    metadata,
    _id("review_id"),
    Column(
        "operation_id",
        Text,
        ForeignKey(operations.c.operation_id),
        nullable=False,
    ),
    Column(
        "action_record_id",
        Uuid,
        ForeignKey(action_records.c.action_record_id),
        nullable=False,
    ),
    Column("policy_revision", Text, nullable=False),
    _time("requested_at"),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("closed_at", DateTime(timezone=True)),
    CheckConstraint("expires_at > requested_at", name="expires_after_request"),
    Index(
        "uq_review_requests_open_operation_id",
        "operation_id",
        unique=True,
        postgresql_where=text("closed_at IS NULL"),
    ),
)

# A reviewer's decision on one review request: approved, or rejected.
approvals = Table(
    "approvals",
    metadata,
    _id("approval_id"),
    Column(
        "review_id",
        Uuid,
        ForeignKey(review_requests.c.review_id),
        nullable=False,
        unique=True,
    ),
    Column("reviewer", Text, nullable=False),
    Column("approved", Boolean, nullable=False),
    _time("decided_at"),
)

# The effect, written once per operation. Its reference to the approval is the
# record that the approval was consumed.
previews = Table(
    "previews",
    metadata,
    _id("preview_id"),
    Column(
        "operation_id",
        Text,
        ForeignKey(operations.c.operation_id),
        nullable=False,
        unique=True,
    ),
    Column(
        "approval_id",
        Uuid,
        ForeignKey(approvals.c.approval_id),
        nullable=False,
        unique=True,
    ),
    Column("patch_digest", Text, nullable=False),
    _time("written_at"),
    _digest("patch_digest"),
)
