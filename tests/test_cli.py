"""The command line offers one subcommand per role."""

from pathlib import Path

import pytest

from briarhedge.cli import database_url, main

EXAMPLE = Path(__file__).parents[1] / "config" / "briarhedge.example.toml"


def test_help_names_every_role(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        main(["--help"])

    assert exited.value.code == 0
    help_text = capsys.readouterr().out
    for role in ["gateway", "review", "checker-runner", "replay", "export"]:
        assert role in help_text


@pytest.mark.parametrize("command", ["replay", "export"])
def test_a_command_not_built_yet_fails(command: str) -> None:
    with pytest.raises(SystemExit) as exited:
        main([command])

    assert exited.value.code == f"briarhedge {command}: not built yet"


def test_the_gateway_needs_a_configuration() -> None:
    with pytest.raises(SystemExit) as exited:
        main(["gateway"])

    assert exited.value.code == 2


def test_the_gateway_refuses_a_plain_token_without_repeating_it(
    tmp_path: Path,
) -> None:
    secret = "plain-text-credential"
    path = tmp_path / "briarhedge.toml"
    hashed = 'token_sha256 = "' + "0" * 64
    path.write_text(EXAMPLE.read_text().replace(hashed, f'token_sha256 = "{secret}'))

    with pytest.raises(SystemExit) as exited:
        main(["gateway", "--config", str(path)])

    message = str(exited.value.code)
    assert message.startswith(f"briarhedge gateway: {path}: ")
    assert "agents.agent-a.token_sha256" in message
    assert secret not in message


def test_the_gateway_needs_its_database_and_opa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BRIARHEDGE_DATABASE_URL", raising=False)
    monkeypatch.delenv("BRIARHEDGE_OPA_URL", raising=False)

    with pytest.raises(SystemExit) as exited:
        main(["gateway", "--config", str(EXAMPLE)])

    assert exited.value.code == (
        "briarhedge gateway: set BRIARHEDGE_DATABASE_URL, BRIARHEDGE_OPA_URL"
    )


def test_a_database_password_comes_from_the_file_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "database_password").write_text("from-the-file\n")
    url = "postgresql+psycopg://briarhedge_gateway@postgres/postgres"
    monkeypatch.setenv("BRIARHEDGE_DATABASE_URL", url)
    monkeypatch.setenv(
        "BRIARHEDGE_DATABASE_PASSWORD_FILE", str(tmp_path / "database_password")
    )

    found = database_url("gateway")

    assert (found.username, found.password, found.host) == (
        "briarhedge_gateway",
        "from-the-file",
        "postgres",
    )
