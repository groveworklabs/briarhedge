"""The checker runner runs a checker on its checkout with only the configured
variables and a fresh temporary directory, one run per checkout at a time; the
gateway reads its answer, and anything but an answer blocks."""

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
from conftest import RUNNER

from briarhedge import runner
from briarhedge.config import Environment
from briarhedge.evidence import Unavailable, check
from briarhedge.messages import Malformed

SCRIPTED = Path(__file__).with_name("scripted_checker.py")
FIXED = {
    "TMPDIR",
    "HOME",
    "CHECKOUT",
    "PYTHONDONTWRITEBYTECODE",
    "PYTHONSAFEPATH",
    "PYTEST_ADDOPTS",
}

pytestmark = pytest.mark.anyio


@pytest.fixture
async def client() -> Any:
    transport = httpx.ASGITransport(runner.app())
    async with httpx.AsyncClient(transport=transport) as client:
        yield client


def scripted(
    checkout: Path, behaviour: str, timeout: int = 30, **variables: str
) -> Environment:
    return Environment(
        checkout=str(checkout),
        checker=[sys.executable, str(SCRIPTED), behaviour],
        receipt=[sys.executable, str(SCRIPTED), behaviour],
        variables=variables,
        timeout=timeout,
        runner=RUNNER,
    )


async def run(client: httpx.AsyncClient, environment: Environment) -> Any:
    """What the checker printed, through the runner."""
    response = await client.post(
        f"{RUNNER}/run",
        json={
            "checkout": environment.checkout,
            "command": environment.checker,
            "variables": environment.variables,
            "timeout": environment.timeout,
        },
    )
    assert response.status_code == 200
    return json.loads(response.content)


@pytest.mark.parametrize(
    "verdict", ["pass", "fail", "stale", "missing", "inconclusive", "unheard-of"]
)
async def test_the_answer_is_the_checkers(
    client: httpx.AsyncClient, tmp_path: Path, verdict: str
) -> None:
    answer = await check(client, scripted(tmp_path, verdict))

    assert (answer.verdict, answer.test_summary) == (verdict, f"scripted {verdict}")
    assert answer.passed is (verdict == "pass")


@pytest.mark.parametrize("behaviour", ["crash", "flood"])
async def test_a_crash_or_a_flood_is_unavailable(
    client: httpx.AsyncClient, tmp_path: Path, behaviour: str
) -> None:
    with pytest.raises(Unavailable, match="502"):
        await check(client, scripted(tmp_path, behaviour))


async def test_a_timeout_is_unavailable_and_kills_the_whole_check(
    client: httpx.AsyncClient, tmp_path: Path
) -> None:
    start = time.monotonic()
    with pytest.raises(Unavailable, match="504"):
        await check(client, scripted(tmp_path, "hang", timeout=1))

    assert time.monotonic() - start < 10
    child = int(await anyio.Path(tmp_path / "child.pid").read_text())
    for _ in range(50):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            break
        await anyio.sleep(0.1)
    else:
        pytest.fail("the check's child outlived it")


async def test_a_command_that_cannot_start_is_unavailable(
    client: httpx.AsyncClient, tmp_path: Path
) -> None:
    environment = scripted(tmp_path, "pass").model_copy(
        update={"checker": [str(tmp_path / "missing")]}
    )
    with pytest.raises(Unavailable, match="502"):
        await check(client, environment)


async def test_an_unreachable_runner_is_unavailable(tmp_path: Path) -> None:
    environment = scripted(tmp_path, "pass").model_copy(
        update={"runner": "http://127.0.0.1:9"}
    )
    async with httpx.AsyncClient() as client:
        with pytest.raises(Unavailable, match="unreachable"):
            await check(client, environment)


@pytest.mark.parametrize("behaviour", ["garbage", "wrong-digest"])
async def test_an_answer_that_cannot_be_read_is_malformed(
    client: httpx.AsyncClient, tmp_path: Path, behaviour: str
) -> None:
    with pytest.raises(Malformed):
        await check(client, scripted(tmp_path, behaviour))


async def test_the_environment_is_only_the_configured_variables(
    client: httpx.AsyncClient, tmp_path: Path
) -> None:
    configured = scripted(
        tmp_path, "environment", LANG="C.UTF-8", PYTHONDONTWRITEBYTECODE=""
    )
    first = await run(client, configured)
    second = await run(client, configured)

    # macOS adds __CF_USER_TEXT_ENCODING to every process it starts.
    names = set(first["environment"]) - {"__CF_USER_TEXT_ENCODING"}
    assert names == {"LANG"} | FIXED
    assert first["environment"]["LANG"] == "C.UTF-8"
    # The runner's own settings win over a configured variable.
    assert first["environment"]["PYTHONDONTWRITEBYTECODE"] == "1"
    assert first["environment"]["PYTEST_ADDOPTS"] == "-p no:cacheprovider"
    assert first["environment"]["PYTHONSAFEPATH"] == "1"
    # The command learns where the checkout is, but never starts in it.
    assert first["environment"]["CHECKOUT"] == str(tmp_path)
    # A fresh, empty temporary directory for each run, its working directory,
    # removed afterwards.
    tmp = first["environment"]["TMPDIR"]
    assert await anyio.Path(first["cwd"]).resolve() == await anyio.Path(tmp).resolve()
    assert first["tmp_entries"] == second["tmp_entries"] == []
    assert tmp != second["environment"]["TMPDIR"]
    assert not await anyio.Path(tmp).exists()


async def test_python_never_imports_from_its_working_directory(
    client: httpx.AsyncClient, tmp_path: Path
) -> None:
    # A check may write where a later Python process of the same run starts.
    probe = (
        "import importlib, json, pathlib\n"
        "pathlib.Path('planted.py').write_text('')\n"
        "importlib.invalidate_caches()\n"
        "try:\n    import planted\n"
        "except ImportError:\n    print(json.dumps('ignored'))\n"
        "else:\n    print(json.dumps('imported'))\n"
    )
    environment = scripted(tmp_path, "pass").model_copy(
        update={"checker": [sys.executable, "-c", probe]}
    )

    assert await run(client, environment) == "ignored"


async def test_one_run_per_checkout_at_a_time(
    client: httpx.AsyncClient, tmp_path: Path
) -> None:
    other = tmp_path / "other"
    other.mkdir()
    runs: dict[str, Any] = {}

    async def slow(name: str, checkout: Path) -> None:
        runs[name] = await run(client, scripted(checkout, "slow"))

    async with anyio.create_task_group() as group:
        group.start_soon(slow, "first", tmp_path)
        group.start_soon(slow, "second", tmp_path)
        group.start_soon(slow, "elsewhere", other)

    first, second = sorted([runs["first"], runs["second"]], key=lambda r: r["start"])
    assert first["end"] <= second["start"]
    # Another checkout runs alongside.
    assert (
        runs["elsewhere"]["start"] < first["end"]
        or second["start"] < runs["elsewhere"]["end"]
    )


async def test_a_request_that_is_not_a_run_is_refused(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(f"{RUNNER}/run", json={"command": ["true"]})

    assert response.status_code == 400
