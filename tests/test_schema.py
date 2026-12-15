"""The migrations build the schema on an empty database and the newest one
round-trips; the schema's constraints and its two roles hold guarantees 2 to 4
(ADR-0001). Each test gets a new database in the test profile's PostgreSQL."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, make_url, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"
DIGEST = "sha256:" + "0" * 64
LATER = datetime(2100, 1, 1, tzinfo=UTC)

# Each immutable table, with a column to try to update.
IMMUTABLE = {
    "action_records": "principal",
    "stored_copies": "patch",
    "decisions": "reason",
    "approvals": "reviewer",
    "previews": "patch_digest",
}
# Every privilege each role holds: "table: PRIVILEGE" or "table.column: PRIVILEGE".
PRIVILEGES = {
    "briarhedge_gateway": {
        *(
            f"{table}: {privilege}"
            for table in [
                "operations",
                "action_records",
                "stored_copies",
                "decisions",
                "review_requests",
                "previews",
            ]
            for privilege in ["SELECT", "INSERT"]
        ),
        "operations.state: UPDATE",
        "review_requests.closed_at: UPDATE",
        "approvals: SELECT",
    },
    "briarhedge_review": {
        "review_requests: SELECT",
        "action_records: SELECT",
        "stored_copies: SELECT",
        "approvals: SELECT",
        "previews.preview_id: SELECT",
        "previews.operation_id: SELECT",
        "previews.patch_digest: SELECT",
        "approvals.review_id: INSERT",
        "approvals.reviewer: INSERT",
        "approvals.approved: INSERT",
    },
}


def alembic() -> Config:
    return Config(toml_file=PYPROJECT)


@pytest.fixture
def database_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A new, empty database, which BRIARHEDGE_DATABASE_URL names for Alembic."""
    server = os.environ["BRIARHEDGE_DATABASE_URL"]
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    name = f"briarhedge_test_{uuid4().hex}"
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(server).set(database=name).render_as_string(hide_password=False)
    monkeypatch.setenv("BRIARHEDGE_DATABASE_URL", url)
    try:
        yield url
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def database(database_url: str) -> Iterator[Connection]:
    """A connection, in autocommit, to a database at the newest revision."""
    command.upgrade(alembic(), "head")
    engine = create_engine(database_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            yield connection
    finally:
        engine.dispose()


@contextmanager
def as_role(connection: Connection, role: str) -> Iterator[None]:
    connection.execute(text(f"SET ROLE {role}"))
    try:
        yield
    finally:
        connection.execute(text("RESET ROLE"))


def insert(connection: Connection, table: str, **values: object) -> Any:
    names = ", ".join(values)
    params = ", ".join(f":{name}" for name in values)
    statement = f"INSERT INTO {table} ({names}) VALUES ({params}) RETURNING *"
    return connection.execute(text(statement), values).one()


def operation(connection: Connection, operation_id: str) -> None:
    insert(
        connection,
        "operations",
        operation_id=operation_id,
        principal="agent-a",
        project="parcel-desk",
        environment="demo",
        patch_digest=DIGEST,
        evidence_digest=DIGEST,
    )


def review(connection: Connection, operation_id: str) -> UUID:
    record = insert(
        connection,
        "action_records",
        principal="agent-a",
        tool="publish_preview",
        arguments="{}",
        project="parcel-desk",
        environment="demo",
        operation_id=operation_id,
        patch_digest=DIGEST,
        evidence_digest=DIGEST,
    )
    review_id: UUID = insert(
        connection,
        "review_requests",
        operation_id=operation_id,
        action_record_id=record.action_record_id,
        policy_revision="r1",
        expires_at=LATER,
    ).review_id
    return review_id


def approval(connection: Connection, review_id: UUID) -> UUID:
    approval_id: UUID = insert(
        connection, "approvals", review_id=review_id, reviewer="reviewer", approved=True
    ).approval_id
    return approval_id


def close(connection: Connection, review_id: UUID) -> None:
    connection.execute(
        text(
            "UPDATE review_requests SET closed_at = clock_timestamp()"
            " WHERE review_id = :review_id"
        ),
        {"review_id": review_id},
    )


def preview(connection: Connection, operation_id: str, approval_id: UUID) -> None:
    insert(
        connection,
        "previews",
        operation_id=operation_id,
        approval_id=approval_id,
        patch_digest=DIGEST,
    )


def test_the_migrations_apply_to_an_empty_database_and_the_newest_round_trips(
    database_url: str,
) -> None:
    config = alembic()
    command.upgrade(config, "head")
    command.downgrade(config, "-1")
    command.upgrade(config, "head")
    command.check(config)


def test_operation_ids_are_unique(database: Connection) -> None:
    operation(database, "op-1")

    with pytest.raises(IntegrityError, match="pk_operations"):
        operation(database, "op-1")


def test_an_operation_has_at_most_one_open_review(database: Connection) -> None:
    operation(database, "op-1")
    first = review(database, "op-1")

    with pytest.raises(IntegrityError, match="uq_review_requests_open_operation_id"):
        review(database, "op-1")
    close(database, first)
    review(database, "op-1")


def test_an_operation_and_an_approval_each_have_at_most_one_preview(
    database: Connection,
) -> None:
    operation(database, "op-1")
    operation(database, "op-2")
    first = review(database, "op-1")
    first_approval = approval(database, first)
    close(database, first)
    second_approval = approval(database, review(database, "op-1"))
    preview(database, "op-1", first_approval)

    with pytest.raises(IntegrityError, match="uq_previews_operation_id"):
        preview(database, "op-1", second_approval)
    with pytest.raises(IntegrityError, match="uq_previews_approval_id"):
        preview(database, "op-2", first_approval)


def test_each_role_holds_exactly_its_privileges(database: Connection) -> None:
    for role, expected in PRIVILEGES.items():
        held = database.execute(
            text(
                """
                SELECT c.relname || ': ' || a.privilege_type
                FROM pg_class c, aclexplode(c.relacl) a
                WHERE c.relnamespace = 'public'::regnamespace
                  AND a.grantee = CAST(:role AS regrole)
                UNION ALL
                SELECT c.relname || '.' || t.attname || ': ' || a.privilege_type
                FROM pg_attribute t
                JOIN pg_class c ON c.oid = t.attrelid, aclexplode(t.attacl) a
                WHERE c.relnamespace = 'public'::regnamespace
                  AND a.grantee = CAST(:role AS regrole)
                """
            ),
            {"role": role},
        ).scalars()
        assert set(held) == expected, role


def test_the_gateway_cannot_record_an_approval(database: Connection) -> None:
    operation(database, "op-1")
    review_id = review(database, "op-1")

    with as_role(database, "briarhedge_gateway"):
        with pytest.raises(ProgrammingError, match="permission denied"):
            approval(database, review_id)


def test_the_review_service_records_approvals_on_the_database_clock(
    database: Connection,
) -> None:
    operation(database, "op-1")
    review_id = review(database, "op-1")

    with as_role(database, "briarhedge_review"):
        with pytest.raises(ProgrammingError, match="permission denied"):
            insert(
                database,
                "approvals",
                review_id=review_id,
                reviewer="reviewer",
                approved=True,
                decided_at=LATER,
            )
        approval(database, review_id)


@pytest.mark.parametrize("role", PRIVILEGES)
def test_no_role_can_update_or_delete_a_record(database: Connection, role: str) -> None:
    with as_role(database, role):
        for table, column in IMMUTABLE.items():
            for statement in [
                f"UPDATE {table} SET {column} = {column}",
                f"DELETE FROM {table}",
                f"TRUNCATE {table}",
            ]:
                with pytest.raises(ProgrammingError, match="permission denied"):
                    database.execute(text(statement))
