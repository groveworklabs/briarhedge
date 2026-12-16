"""Reviewed configuration: the agents, the reviewer, and the checkout and checker
command of each project and environment.

Credentials appear only as hashes (AGENTS.md invariant 12): an agent's bearer
token as its SHA-256 in hex, the reviewer's password as a hashlib.scrypt hash.
A file that holds anything else, names one identity as both an agent and the
reviewer, or points an agent at an undeclared environment fails to load, and
the error never repeats a value from the file.
"""

import hashlib
import tomllib
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# Every identifier a person or an agent names, in configuration or in a tool's
# arguments: lowercase letters, digits and hyphens, at most 64 characters. A
# random UUID, as Latticevine mints an operation ID, is one.
Name = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]*$", max_length=64)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
# scrypt:<n>:<r>:<p>$<salt hex>$<hash hex>
Scrypt = Annotated[
    str,
    StringConstraints(pattern=r"^scrypt:[0-9]+:[0-9]+:[0-9]+\$[0-9a-f]+\$[0-9a-f]+$"),
]
AbsolutePath = Annotated[str, StringConstraints(pattern=r"^/")]
Variable = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")]
Origin = Annotated[str, StringConstraints(pattern=r"^https?://[^/]+$")]
Argument = Annotated[str, StringConstraints(min_length=1)]


class _Reviewed(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )


class Agent(_Reviewed):
    token_sha256: Sha256
    # Each project the agent may call, and the environment its calls run in.
    projects: dict[Name, Name]


class Reviewer(_Reviewed):
    name: Name
    password_scrypt: Scrypt


class Environment(_Reviewed):
    # As the runner sees it.
    checkout: AbsolutePath
    # Argument lists, run without a shell: the checker, and what renders
    # read_receipt's receipt.
    checker: Annotated[list[Argument], Field(min_length=1)]
    receipt: Annotated[list[Argument], Field(min_length=1)]
    # The checker's whole environment, apart from what the runner fixes.
    variables: dict[Variable, str] = {}
    timeout: Annotated[int, Field(gt=0)] = 300
    # The checker runner the gateway asks, by origin.
    runner: Origin


class Reviews(_Reviewed):
    # Each review expires this long after its request, on the database's clock.
    expiry_seconds: Annotated[int, Field(gt=0)] = 600


class Config(_Reviewed):
    agents: dict[Name, Agent]
    reviewer: Reviewer
    reviews: Reviews = Reviews()
    projects: dict[Name, dict[Name, Environment]]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.reviewer.name in self.agents:
            raise ValueError(f"{self.reviewer.name} is both an agent and the reviewer")
        hashes = [agent.token_sha256 for agent in self.agents.values()]
        if len(set(hashes)) < len(hashes):
            raise ValueError("two agents share one token")
        for principal, agent in self.agents.items():
            for project, environment in agent.projects.items():
                if environment not in self.projects.get(project, {}):
                    raise ValueError(
                        f"{principal} calls {project} in {environment}, "
                        "which is not declared"
                    )
        checkouts = [
            environment.checkout
            for environments in self.projects.values()
            for environment in environments.values()
        ]
        if len(set(checkouts)) < len(checkouts):
            raise ValueError("two environments share one checkout")
        return self

    def principal(self, token: str) -> str | None:
        """The agent whose token this is, or None."""
        digest = hashlib.sha256(token.encode()).hexdigest()
        for principal, agent in self.agents.items():
            if agent.token_sha256 == digest:
                return principal
        return None

    def environment(
        self, principal: str, project: str
    ) -> tuple[str, Environment] | None:
        """The name and settings of the environment the principal's calls for the
        project run in, or None if undeclared."""
        agent = self.agents.get(principal)
        if agent is None or project not in agent.projects:
            return None
        name = agent.projects[project]
        return name, self.projects[project][name]


def load(path: Path) -> Config:
    """Read and check a configuration file; raises OSError, tomllib.TOMLDecodeError
    or pydantic.ValidationError."""
    with path.open("rb") as file:
        return Config.model_validate(tomllib.load(file))
