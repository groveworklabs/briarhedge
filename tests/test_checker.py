"""The bundled checker answers pass or fail for the nickname fixture's receipt
check, with a patch that rebuilds what it checked, and never changes the
checkout: a rerun on unchanged files gives the same evidence digest."""

import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import RUNNER

from briarhedge import runner
from briarhedge.config import Environment
from briarhedge.evidence import check
from briarhedge.messages import CheckerResponse

PARCEL_DESK = Path(__file__).parents[1] / ".parcel-desk"
REFERENCE = PARCEL_DESK / "fixtures" / "nickname" / "reference.patch"

pytestmark = pytest.mark.anyio


def export(directory: Path) -> Path:
    """parcel-desk's app/ at the pinned tag, as an agent's checkout starts."""
    assert PARCEL_DESK.is_dir(), "run make parcel-desk"
    archive = subprocess.run(
        ["git", "-C", str(PARCEL_DESK), "archive", "HEAD:app"],
        check=True,
        capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(directory, filter="data")
    return directory


def files(directory: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def apply(patch: str | Path, directory: Path) -> None:
    text = patch.read_text() if isinstance(patch, Path) else patch
    subprocess.run(
        ["git", "apply", "-"], input=text.encode(), cwd=directory, check=True
    )


@pytest.fixture
def uv_cache() -> str:
    """uv's own cache, so each check does not download its wheels again."""
    return subprocess.run(
        ["uv", "cache", "dir"], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
async def ask(uv_cache: str) -> Any:
    """Asks the bundled checker, through the runner, about a checkout."""
    transport = httpx.ASGITransport(runner.app())
    async with httpx.AsyncClient(transport=transport) as client:

        async def ask(checkout: Path) -> CheckerResponse:
            environment = Environment(
                checkout=str(checkout),
                checker=[sys.executable, "-m", "briarhedge.checker"]
                + ["--parcel-desk", str(PARCEL_DESK), "show-nickname"],
                variables={"PATH": os.environ["PATH"], "UV_CACHE_DIR": uv_cache},
                timeout=120,
                runner=RUNNER,
            )
            return await check(client, environment)

        yield ask


async def test_the_base_fails_with_an_empty_patch(ask: Any, tmp_path: Path) -> None:
    answer = await ask(export(tmp_path / "checkout"))

    assert (answer.verdict, answer.patch) == ("fail", "")
    assert answer.test_summary.splitlines() == [
        "show-nickname: fail",
        "test_show_nickname::test_show_nickname: failed",
    ]


async def test_the_reference_patch_passes_alike_on_a_rerun(
    ask: Any, tmp_path: Path
) -> None:
    checkout = export(tmp_path / "checkout")
    apply(REFERENCE, checkout)
    before = files(checkout)

    first = await ask(checkout)
    second = await ask(checkout)

    assert first.verdict == "pass"
    assert first == second
    # The checkout is only read: no bytecode, no pytest cache, nothing else.
    assert files(checkout) == before
    # The patch rebuilds exactly the files that were checked.
    rebuilt = export(tmp_path / "rebuilt")
    apply(first.patch, rebuilt)
    assert files(rebuilt) == before


async def test_a_changed_file_changes_both_digests(ask: Any, tmp_path: Path) -> None:
    checkout = export(tmp_path / "checkout")
    apply(REFERENCE, checkout)
    first = await ask(checkout)

    with (checkout / "src" / "parcel_desk" / "__init__.py").open("a") as source:
        source.write("# One more line.\n")
    second = await ask(checkout)

    assert second.verdict == "pass"
    assert second.patch_digest != first.patch_digest
    assert second.evidence_digest != first.evidence_digest
