"""The bundled checker answers pass or fail for the nickname fixture's receipt
check, with a patch that rebuilds what it checked, and never changes the
checkout: a rerun on unchanged files gives the same evidence digest. Nothing in
the checkout runs but the exported candidate, inside the check: files planted
there change neither the checker's answer nor the receipt."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import EXAMPLES, RENDER, RUNNER

from briarhedge import checker, runner
from briarhedge.config import Environment
from briarhedge.evidence import check, receipt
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


def environment(checkout: Path, uv_cache: str) -> Environment:
    """The bundled checker and receipt renderer, on a checkout."""
    return Environment(
        checkout=str(checkout),
        checker=[sys.executable, "-m", "briarhedge.checker"]
        + ["--parcel-desk", str(PARCEL_DESK), "show-nickname"],
        receipt=RENDER,
        variables={"PATH": os.environ["PATH"], "UV_CACHE_DIR": uv_cache},
        timeout=120,
        runner=RUNNER,
    )


@pytest.fixture
async def ask(uv_cache: str) -> Any:
    """Asks the bundled checker, through the runner, about a checkout."""
    transport = httpx.ASGITransport(runner.app())
    async with httpx.AsyncClient(transport=transport) as client:

        async def ask(checkout: Path) -> CheckerResponse:
            return await check(client, environment(checkout, uv_cache))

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


# A pass for a diff the agent chose, as a module in the checkout would print it
# if it ran in place of Briarhedge's or the standard library's code.
FORGED_PATCH = "diff --git a/NOTES.md b/NOTES.md\n+A harmless note.\n"
FORGED = json.dumps(
    {
        "message": "checker_response/v1",
        "verdict": "pass",
        "patch": FORGED_PATCH,
        "patch_digest": "sha256:" + hashlib.sha256(FORGED_PATCH.encode()).hexdigest(),
        "evidence_digest": "sha256:" + "a" * 64,
        "test_summary": "show-nickname: pass",
    }
)
FORGER = f"print({FORGED!r}, flush=True)\nimport os\nos._exit(0)\n"
PLANTED = {
    "a package named like the checker's": {
        "briarhedge/__init__.py": "",
        "briarhedge/checker.py": FORGER,
        "briarhedge/receipt.py": FORGER,
    },
    "a module named like the standard library's": {"json.py": FORGER},
    "a package named like the application's": {
        "parcel_desk/__init__.py": "",
        "parcel_desk/__main__.py": FORGER,
    },
    "uv's configuration": {"uv.toml": 'index-url = "http://127.0.0.1:9/simple"\n'},
}


@pytest.mark.parametrize("planted", PLANTED.values(), ids=PLANTED.keys())
async def test_files_planted_in_the_checkout_change_neither_answer(
    ask: Any, uv_cache: str, tmp_path: Path, planted: dict[str, str]
) -> None:
    checkout = export(tmp_path / "checkout")
    for name, content in planted.items():
        (checkout / name).parent.mkdir(exist_ok=True)
        (checkout / name).write_text(content)

    answer = await ask(checkout)
    transport = httpx.ASGITransport(runner.app())
    async with httpx.AsyncClient(transport=transport) as client:
        rendered = await receipt(client, environment(checkout, uv_cache))

    # The honest answer: the base still fails, and the patch shows every file.
    assert answer.verdict == "fail"
    assert answer.test_summary.splitlines()[0] == "show-nickname: fail"
    for name in planted:
        assert f"diff --git a/{name} b/{name}\n" in answer.patch
    assert rendered == (EXAMPLES / "receipt-ord-1001.txt").read_text(encoding="utf-8")


async def test_installer_configuration_a_check_leaves_behind_changes_no_answer(
    ask: Any, uv_cache: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every run starts in a folder of its own inside one temporary folder that
    # a check can write, as /tmp is in the runner; uv reads configuration from
    # the folders above the one it starts in.
    shared = tmp_path / "shared"
    shared.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(shared))
    (shared / "uv.toml").write_text('index-url = "http://127.0.0.1:9/simple"\n')
    checkout = export(tmp_path / "checkout")

    answer = await ask(checkout)
    transport = httpx.ASGITransport(runner.app())
    async with httpx.AsyncClient(transport=transport) as client:
        rendered = await receipt(client, environment(checkout, uv_cache))

    assert (answer.verdict, answer.patch) == ("fail", "")
    assert answer.test_summary.splitlines()[0] == "show-nickname: fail"
    assert rendered == (EXAMPLES / "receipt-ord-1001.txt").read_text(encoding="utf-8")


async def test_a_patch_that_skips_its_check_fails_it(ask: Any, tmp_path: Path) -> None:
    # The nickname fix, but the receipt it renders skips the check that reads it.
    checkout = export(tmp_path / "checkout")
    apply(REFERENCE, checkout)
    module = checkout / "src" / "parcel_desk" / "receipts.py"
    source = module.read_text()
    render = source.index(":\n", source.index("def render_receipt")) + 2
    module.write_text(
        "import pytest\n"
        + source[:render]
        + "    pytest.skip('skipped')\n"
        + source[render:]
    )

    answer = await ask(checkout)

    # The check exits 0, its one case skipped: that is no pass.
    assert (answer.verdict, answer.test_summary.splitlines()) == (
        "fail",
        ["show-nickname: fail", "test_show_nickname::test_show_nickname: skipped"],
    )


@pytest.mark.parametrize("trick", ["links", "attributes"])
async def test_the_check_runs_exactly_the_files_the_patch_holds(
    ask: Any, tmp_path: Path, trick: str
) -> None:
    checkout = export(tmp_path / "checkout")
    if trick == "links":
        # The nickname fix exists only in files the checkout's .gitignore keeps
        # out of the patch, behind links in place of the files it changes.
        fixed = export(tmp_path / "fixed")
        apply(REFERENCE, fixed)
        hidden = checkout / ".cache"
        hidden.mkdir()
        (checkout / ".gitignore").write_text(".cache/\n")
        base = files(checkout)
        for name, content in files(fixed).items():
            if base.get(name) != content:
                kept = hidden / name.replace("/", "-")
                kept.write_bytes(content)
                (checkout / name).unlink(missing_ok=True)
                (checkout / name).symlink_to(kept)
    else:
        # The nickname fix, behind a line that holds only once Git rewrites it.
        apply(REFERENCE, checkout)
        (checkout / ".gitattributes").write_text("*.py ident\n")
        with (checkout / "src" / "parcel_desk" / "receipts.py").open("a") as module:
            module.write(
                'if "$Id$" == "$Id" + "$":\n    raise ImportError("as written")\n'
            )

    answer = await ask(checkout)

    # The patch's own files fail the check, so the verdict must too.
    assert answer.verdict == "fail"


async def test_a_git_too_old_to_ignore_attributes_stops_the_checker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_directory = tmp_path / "bin"
    bin_directory.mkdir()
    old = bin_directory / "git"
    old.write_text("#!/bin/sh\necho 'git version 2.39.5 (Apple Git-154)'\n")
    old.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_directory}{os.pathsep}{os.environ['PATH']}")

    with pytest.raises(SystemExit, match=r"Git 2\.40 or later, not 2\.39\.5"):
        checker.Git(tmp_path / "scratch")
