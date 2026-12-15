"""The command line offers one subcommand per role."""

import pytest

from briarhedge.cli import main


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
