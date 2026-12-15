"""Create the tables and the two application roles.

The gateway's role writes operations, action records, stored copies, decisions,
review requests and previews, and may only close a review or change an
operation's state. The review service's role reads what a reviewer needs and
inserts approvals, whose time only the database's clock can set. Neither role
can update or delete action records, stored copies, decisions, approvals or
previews (ADR-0001). Each service's login role is made a member of one of them
when the service connects.

Revision ID: 0001
Revises:
Create Date: 2026-12-15 15:41:45.087208

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# Never change these once merged: a database records the revision it is at.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = ("briarhedge_gateway", "briarhedge_review")
GRANTS = [
    "GRANT SELECT, INSERT ON operations, action_records, stored_copies, decisions,"
    " review_requests, previews TO briarhedge_gateway",
    "GRANT UPDATE (state) ON operations TO briarhedge_gateway",
    "GRANT UPDATE (closed_at) ON review_requests TO briarhedge_gateway",
    "GRANT SELECT ON approvals TO briarhedge_gateway",
    "GRANT SELECT ON review_requests, action_records, stored_copies, approvals"
    " TO briarhedge_review",
    "GRANT SELECT (preview_id, operation_id, patch_digest) ON previews"
    " TO briarhedge_review",
    "GRANT INSERT (review_id, reviewer, approved) ON approvals TO briarhedge_review",
]


def upgrade() -> None:
    op.create_table(
        "action_records",
        sa.Column(
            "action_record_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("principal", sa.Text(), nullable=False),
        sa.Column("tool", sa.Text(), nullable=False),
        sa.Column("arguments", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("project", sa.Text(), nullable=False),
        sa.Column("environment", sa.Text(), nullable=True),
        sa.Column("operation_id", sa.Text(), nullable=True),
        sa.Column("patch_digest", sa.Text(), nullable=True),
        sa.Column("evidence_digest", sa.Text(), nullable=True),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "evidence_digest ~ '^sha256:[0-9a-f]{64}$'",
            name=op.f("ck_action_records_evidence_digest"),
        ),
        sa.CheckConstraint(
            "patch_digest ~ '^sha256:[0-9a-f]{64}$'",
            name=op.f("ck_action_records_patch_digest"),
        ),
        sa.CheckConstraint(
            "tool IN ('read_receipt', 'check_patch', 'publish_preview')",
            name=op.f("ck_action_records_tool"),
        ),
        sa.PrimaryKeyConstraint("action_record_id", name=op.f("pk_action_records")),
    )
    op.create_table(
        "operations",
        sa.Column("operation_id", sa.Text(), nullable=False),
        sa.Column("principal", sa.Text(), nullable=False),
        sa.Column("project", sa.Text(), nullable=False),
        sa.Column("environment", sa.Text(), nullable=False),
        sa.Column("patch_digest", sa.Text(), nullable=False),
        sa.Column("evidence_digest", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), server_default="open", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "evidence_digest ~ '^sha256:[0-9a-f]{64}$'",
            name=op.f("ck_operations_evidence_digest"),
        ),
        sa.CheckConstraint(
            "patch_digest ~ '^sha256:[0-9a-f]{64}$'",
            name=op.f("ck_operations_patch_digest"),
        ),
        sa.CheckConstraint(
            "state IN ('open', 'completed', 'rejected')",
            name=op.f("ck_operations_state"),
        ),
        sa.PrimaryKeyConstraint("operation_id", name=op.f("pk_operations")),
    )
    op.create_table(
        "decisions",
        sa.Column(
            "decision_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("action_record_id", sa.Uuid(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("policy_revision", sa.Text(), nullable=True),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "outcome IN ('allow', 'deny', 'review', 'error')",
            name=op.f("ck_decisions_outcome"),
        ),
        sa.ForeignKeyConstraint(
            ["action_record_id"],
            ["action_records.action_record_id"],
            name=op.f("fk_decisions_action_record_id"),
        ),
        sa.PrimaryKeyConstraint("decision_id", name=op.f("pk_decisions")),
        sa.UniqueConstraint(
            "action_record_id", name=op.f("uq_decisions_action_record_id")
        ),
    )
    op.create_table(
        "review_requests",
        sa.Column(
            "review_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("operation_id", sa.Text(), nullable=False),
        sa.Column("action_record_id", sa.Uuid(), nullable=False),
        sa.Column("policy_revision", sa.Text(), nullable=False),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "expires_at > requested_at",
            name=op.f("ck_review_requests_expires_after_request"),
        ),
        sa.ForeignKeyConstraint(
            ["action_record_id"],
            ["action_records.action_record_id"],
            name=op.f("fk_review_requests_action_record_id"),
        ),
        sa.ForeignKeyConstraint(
            ["operation_id"],
            ["operations.operation_id"],
            name=op.f("fk_review_requests_operation_id"),
        ),
        sa.PrimaryKeyConstraint("review_id", name=op.f("pk_review_requests")),
    )
    op.create_index(
        "uq_review_requests_open_operation_id",
        "review_requests",
        ["operation_id"],
        unique=True,
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.create_table(
        "stored_copies",
        sa.Column("action_record_id", sa.Uuid(), nullable=False),
        sa.Column("patch", sa.Text(), nullable=False),
        sa.Column("test_summary", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "char_length(test_summary) <= 4096",
            name=op.f("ck_stored_copies_test_summary"),
        ),
        sa.ForeignKeyConstraint(
            ["action_record_id"],
            ["action_records.action_record_id"],
            name=op.f("fk_stored_copies_action_record_id"),
        ),
        sa.PrimaryKeyConstraint("action_record_id", name=op.f("pk_stored_copies")),
    )
    op.create_table(
        "approvals",
        sa.Column(
            "approval_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer", sa.Text(), nullable=False),
        sa.Column("approved", sa.Boolean(), nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["review_requests.review_id"],
            name=op.f("fk_approvals_review_id"),
        ),
        sa.PrimaryKeyConstraint("approval_id", name=op.f("pk_approvals")),
        sa.UniqueConstraint("review_id", name=op.f("uq_approvals_review_id")),
    )
    op.create_table(
        "previews",
        sa.Column(
            "preview_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("operation_id", sa.Text(), nullable=False),
        sa.Column("approval_id", sa.Uuid(), nullable=False),
        sa.Column("patch_digest", sa.Text(), nullable=False),
        sa.Column(
            "written_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "patch_digest ~ '^sha256:[0-9a-f]{64}$'",
            name=op.f("ck_previews_patch_digest"),
        ),
        sa.ForeignKeyConstraint(
            ["approval_id"],
            ["approvals.approval_id"],
            name=op.f("fk_previews_approval_id"),
        ),
        sa.ForeignKeyConstraint(
            ["operation_id"],
            ["operations.operation_id"],
            name=op.f("fk_previews_operation_id"),
        ),
        sa.PrimaryKeyConstraint("preview_id", name=op.f("pk_previews")),
        sa.UniqueConstraint("approval_id", name=op.f("uq_previews_approval_id")),
        sa.UniqueConstraint("operation_id", name=op.f("uq_previews_operation_id")),
    )
    for role in ROLES:
        op.execute(
            f"DO $$ BEGIN CREATE ROLE {role} NOLOGIN; "
            "EXCEPTION WHEN duplicate_object THEN NULL; END $$"
        )
    for grant in GRANTS:
        op.execute(grant)


def downgrade() -> None:
    # Dropping the tables drops their grants. The roles stay: they belong to
    # the cluster, and another database in it may grant to them.
    op.drop_table("previews")
    op.drop_table("approvals")
    op.drop_table("stored_copies")
    op.drop_index(
        "uq_review_requests_open_operation_id",
        table_name="review_requests",
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.drop_table("review_requests")
    op.drop_table("decisions")
    op.drop_table("operations")
    op.drop_table("action_records")
