"""Prepares the Compose stack before its services start.

`credentials` makes each disposable credential once, as a file under the
secrets directory: one directory per consumer, which Compose mounts as a volume
into only the services that need it. No credential is an environment variable
or on the host's disk, and `docker compose down --volumes` discards them all.

`setup` then migrates the database as its owner, gives the gateway's and the
review service's roles their logins, and writes the configuration from the
example, with the demo agent's token and the reviewer's password only as hashes
(AGENTS.md invariant 12).
"""

import hashlib
import json
import re
import secrets
import tomllib
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config as Alembic
from psycopg import sql
from sqlalchemy import URL, create_engine

from briarhedge import review
from briarhedge.config import Config

# Each credential, by its file under the secrets directory.
POSTGRES = "postgres/password"
GATEWAY = "gateway/database_password"
REVIEW = "review/database_password"
AGENT_TOKEN = "demo/agent_token"
REVIEWER_PASSWORD = "demo/reviewer_password"
CREDENTIALS = [POSTGRES, GATEWAY, REVIEW, AGENT_TOKEN, REVIEWER_PASSWORD]
# The principal the demo's token belongs to.
DEMO_AGENT = "agent-a"
MIGRATIONS = Path(__file__).with_name("migrations")


def credentials(directory: Path) -> list[str]:
    """Write each credential that does not exist yet; returns those written."""
    written = []
    for name in CREDENTIALS:
        path = directory / name
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        draft = path.with_suffix(".new")
        draft.write_text(secrets.token_hex(32))
        # Readable inside its volume, which only its consumers mount.
        draft.chmod(0o444)
        draft.rename(path)
        written.append(name)
    return written


def read(directory: Path, name: str) -> str:
    return (directory / name).read_text().strip()


def setup(owner: URL, directory: Path, example: Path, output: Path) -> None:
    """Migrate, give the service roles their logins, and write the configuration."""
    migrations = Alembic()
    migrations.set_main_option("script_location", str(MIGRATIONS))
    migrations.attributes["url"] = owner.render_as_string(hide_password=False)
    command.upgrade(migrations, "head")

    engine = create_engine(owner, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            cursor = connection.connection.dbapi_connection.cursor()  # type: ignore[union-attr]
            for role, name in [
                ("briarhedge_gateway", GATEWAY),
                ("briarhedge_review", REVIEW),
            ]:
                cursor.execute(
                    sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
                        sql.Identifier(role), sql.Literal(read(directory, name))
                    )
                )
    finally:
        engine.dispose()

    with example.open("rb") as file:
        document = tomllib.load(file)
    token = read(directory, AGENT_TOKEN)
    document["agents"][DEMO_AGENT]["token_sha256"] = hashlib.sha256(
        token.encode()
    ).hexdigest()
    document["reviewer"]["password_scrypt"] = review.scrypt_hash(
        read(directory, REVIEWER_PASSWORD)
    )
    Config.model_validate(document)
    draft = output.with_suffix(".new")
    draft.write_text(toml(document))
    draft.rename(output)


def toml(document: dict[str, Any]) -> str:
    """The configuration as TOML: each top-level mapping, and each mapping
    holding another mapping, is a table; any other mapping is an inline table."""
    lines: list[str] = []

    def table(path: list[str], mapping: dict[str, Any]) -> None:
        values = {k: v for k, v in mapping.items() if not _is_table(v)}
        if values:
            lines.append(f"[{'.'.join(_key(part) for part in path)}]")
            lines.extend(f"{_key(k)} = {_value(v)}" for k, v in values.items())
            lines.append("")
        for key, value in mapping.items():
            if _is_table(value):
                table([*path, key], value)

    for key, value in document.items():
        table([key], value)
    return "\n".join(lines)


def _is_table(value: Any) -> bool:
    return isinstance(value, dict) and any(
        isinstance(item, dict) for item in value.values()
    )


def _key(key: str) -> str:
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else json.dumps(key)


def _value(value: Any) -> str:
    if isinstance(value, dict):
        items = ", ".join(f"{_key(k)} = {json.dumps(v)}" for k, v in value.items())
        return f"{{ {items} }}" if items else "{}"
    if isinstance(value, list):
        return "[" + ", ".join(json.dumps(item) for item in value) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | str):
        return json.dumps(value)
    raise TypeError(f"no TOML for {type(value).__name__}")
