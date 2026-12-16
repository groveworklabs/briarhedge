"""Reviewed configuration loads only with hashed credentials, separate agent and
reviewer identities, and one checkout and checker per project and environment."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from conftest import token
from pydantic import ValidationError

from briarhedge.config import Config, load

EXAMPLE = Path(__file__).parents[1] / "config" / "briarhedge.example.toml"
SECRET = "plain-text-credential"

Change = Callable[[dict[str, Any]], object]


def test_the_example_declares_what_the_expectation_table_assumes() -> None:
    config = load(EXAMPLE)

    assert {name: agent.projects for name, agent in config.agents.items()} == {
        "agent-a": {"parcel-desk": "demo"},
        "agent-b": {"parcel-desk": "sandbox"},
    }
    assert config.reviewer.name == "reviewer"


def test_a_token_maps_to_its_principal(reviewed: dict[str, Any]) -> None:
    config = Config.model_validate(reviewed)

    assert config.principal(token("agent-a")) == "agent-a"
    assert config.principal(token("agent-b")) == "agent-b"
    assert config.principal("unknown") is None
    # The stored hash is not itself a token.
    assert config.principal(reviewed["agents"]["agent-a"]["token_sha256"]) is None


def test_each_project_and_environment_has_one_checkout_and_checker(
    reviewed: dict[str, Any],
) -> None:
    config = Config.model_validate(reviewed)

    found = config.environment("agent-a", "parcel-desk")
    assert found is not None
    name, demo = found
    assert (name, demo.checkout, demo.checker) == ("demo", "/checkouts/demo", ["check"])
    assert config.environment("agent-a", "other-desk") is None
    assert config.environment("agent-b", "parcel-desk") is None
    assert config.environment("reviewer", "parcel-desk") is None


def test_reviews_expire_after_ten_minutes_unless_configured(
    reviewed: dict[str, Any],
) -> None:
    assert Config.model_validate(reviewed).reviews.expiry_seconds == 600
    reviewed["reviews"] = {"expiry_seconds": 90}
    assert Config.model_validate(reviewed).reviews.expiry_seconds == 90


REFUSED: dict[str, Change] = {
    "reviewer is an agent": lambda c: c["reviewer"].update(name="agent-a"),
    "plain token": lambda c: c["agents"]["agent-a"].update(token_sha256=SECRET),
    "token beside its hash": lambda c: c["agents"]["agent-a"].update(token=SECRET),
    "plain password": lambda c: c["reviewer"].update(password_scrypt=SECRET),
    "password beside its hash": lambda c: c["reviewer"].update(password=SECRET),
    "shared token": lambda c: c["agents"]["agent-b"].update(
        token_sha256=c["agents"]["agent-a"]["token_sha256"]
    ),
    "undeclared environment": lambda c: c["agents"]["agent-a"].update(
        projects={"parcel-desk": "staging"}
    ),
    "undeclared project": lambda c: c["agents"]["agent-a"].update(
        projects={"third-desk": "demo"}
    ),
    "shared checkout": lambda c: c["projects"]["other-desk"]["sandbox"].update(
        checkout="/checkouts/demo"
    ),
    "relative checkout": lambda c: c["projects"]["parcel-desk"]["demo"].update(
        checkout="checkouts/demo"
    ),
    "shell checker": lambda c: c["projects"]["parcel-desk"]["demo"].update(
        checker="pytest -q"
    ),
    "empty checker": lambda c: c["projects"]["parcel-desk"]["demo"].update(checker=[]),
    "bad variable name": lambda c: c["projects"]["parcel-desk"]["demo"].update(
        variables={"A=B": "x"}
    ),
    "runner with a path": lambda c: c["projects"]["parcel-desk"]["demo"].update(
        runner="http://checker-runner:8402/run"
    ),
    "no runner": lambda c: c["projects"]["parcel-desk"]["demo"].pop("runner"),
    "zero timeout": lambda c: c["projects"]["parcel-desk"]["demo"].update(timeout=0),
    "zero expiry": lambda c: c.update(reviews={"expiry_seconds": 0}),
}


@pytest.mark.parametrize("change", REFUSED.values(), ids=REFUSED.keys())
def test_a_configuration_that_breaks_a_rule_fails_to_load(
    reviewed: dict[str, Any], change: Change
) -> None:
    change(reviewed)

    with pytest.raises(ValidationError) as refused:
        Config.model_validate(reviewed)

    assert SECRET not in str(refused.value)
