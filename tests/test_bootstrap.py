"""The stack's credentials are made once, as files only their volumes hold, and
setup migrates, gives the two service roles logins, and writes a configuration
holding only hashes."""

import stat
import tomllib
from pathlib import Path

from sqlalchemy import create_engine, make_url, text

from briarhedge import bootstrap, review
from briarhedge.config import load

EXAMPLE = Path(__file__).parents[1] / "config" / "briarhedge.example.toml"


def test_each_credential_is_made_once(tmp_path: Path) -> None:
    first = bootstrap.credentials(tmp_path)
    values = {name: (tmp_path / name).read_text() for name in bootstrap.CREDENTIALS}
    second = bootstrap.credentials(tmp_path)

    assert first == bootstrap.CREDENTIALS
    assert second == []
    assert {name: (tmp_path / name).read_text() for name in values} == values
    # Random, distinct, and in one directory per consumer.
    assert len(set(values.values())) == len(values)
    assert all(len(value) == 64 for value in values.values())
    assert {Path(name).parent.name for name in values} == {
        "postgres",
        "gateway",
        "review",
        "demo",
    }
    for name in values:
        mode = stat.S_IMODE((tmp_path / name).stat().st_mode)
        assert mode == 0o444


def test_the_configuration_round_trips_through_toml() -> None:
    document = tomllib.loads(EXAMPLE.read_text())

    assert tomllib.loads(bootstrap.toml(document)) == document


def test_setup_migrates_gives_logins_and_writes_only_hashes(
    database_url: str, tmp_path: Path
) -> None:
    secrets = tmp_path / "secrets"
    bootstrap.credentials(secrets)
    output = tmp_path / "briarhedge.toml"

    bootstrap.setup(make_url(database_url), secrets, EXAMPLE, output)

    config = load(output)
    token = bootstrap.read(secrets, bootstrap.AGENT_TOKEN)
    password = bootstrap.read(secrets, bootstrap.REVIEWER_PASSWORD)
    assert config.principal(token) == bootstrap.DEMO_AGENT
    assert review.verify(password, config.reviewer.password_scrypt)
    written = output.read_text()
    for name in bootstrap.CREDENTIALS:
        assert bootstrap.read(secrets, name) not in written
    # Each service role now logs in with its own password, as itself.
    for role, name in [
        ("briarhedge_gateway", bootstrap.GATEWAY),
        ("briarhedge_review", bootstrap.REVIEW),
    ]:
        url = make_url(database_url).set(
            username=role, password=bootstrap.read(secrets, name)
        )
        engine = create_engine(url)
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT current_user")) == role
            assert connection.scalar(text("SELECT count(*) FROM review_requests")) == 0
        engine.dispose()


def test_setup_runs_again_on_the_same_database(
    database_url: str, tmp_path: Path
) -> None:
    secrets = tmp_path / "secrets"
    bootstrap.credentials(secrets)
    output = tmp_path / "briarhedge.toml"

    bootstrap.setup(make_url(database_url), secrets, EXAMPLE, output)
    bootstrap.setup(make_url(database_url), secrets, EXAMPLE, output)

    assert load(output).reviewer.name == "reviewer"
