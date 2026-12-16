import hashlib
from typing import Any

import pytest

RUNNER = "http://checker-runner:8402"


@pytest.fixture
def anyio_backend() -> str:
    """Async tests run on asyncio, as the services do."""
    return "asyncio"


def token(principal: str) -> str:
    """The bearer token the `reviewed` configuration gives a principal."""
    return f"token-{principal}"


@pytest.fixture
def reviewed() -> dict[str, Any]:
    """A reviewed configuration as TOML loads it. Unlike the example, each agent
    may call a different project, so a test can tell whose token was used."""
    return {
        "agents": {
            principal: {
                "token_sha256": hashlib.sha256(token(principal).encode()).hexdigest(),
                "projects": {project: environment},
            }
            for principal, project, environment in [
                ("agent-a", "parcel-desk", "demo"),
                ("agent-b", "other-desk", "sandbox"),
            ]
        },
        "reviewer": {"name": "reviewer", "password_scrypt": "scrypt:16384:8:1$00$00"},
        "projects": {
            "parcel-desk": {
                "demo": {
                    "checkout": "/checkouts/demo",
                    "checker": ["check"],
                    "runner": RUNNER,
                }
            },
            "other-desk": {
                "sandbox": {
                    "checkout": "/checkouts/sandbox",
                    "checker": ["check"],
                    "runner": RUNNER,
                }
            },
        },
    }
