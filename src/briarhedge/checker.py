"""The bundled checker: runs one nickname check on the patch in the checkout the
runner names in CHECKOUT, and prints a checker_response/v1 answer.

    python -m briarhedge.checker --parcel-desk DIR [--wheels DIR] CHECK

The first DIR holds parcel-desk at the pinned tag. The patch is every
difference between its app/ and the checkout that no in-tree .gitignore
excludes. The check runs on app/ with the patch applied, never on the checkout,
so the patch is exactly what was checked and the checkout is only read: nothing
in it runs but that copy, inside the check. A patch that is not UTF-8 stops the
checker with no answer. The check is the fixture's own run_check.py; with
--wheels it installs only from that directory, offline.

The verdict is pass when every case in the check's report passed, fail when a
case did not, and inconclusive when there is no report or no case. The evidence
digest covers the checked files, parcel-desk's files, the check, the checker's
version and each case's outcome, so a rerun on unchanged files gives the same
value.
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from xml.etree import ElementTree

SUMMARY_LIMIT = 4096
# Git's empty tree, as the only source of attributes, so no .gitattributes in
# the checkout rewrites what is recorded or exported.
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


class Git:
    """Git with its own repository and index in a scratch directory, and no
    system or global configuration, so it never touches the trees it reads.
    It applies no attributes and writes links as plain files holding their
    target, so an exported tree is byte for byte what its diff shows. It needs
    Git 2.40 or later, which reads GIT_ATTR_SOURCE; an older Git stops it."""

    def __init__(self, scratch: Path) -> None:
        self._index = scratch / "index"
        self._environment = {
            "GIT_DIR": str(scratch / "git"),
            "GIT_INDEX_FILE": str(self._index),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "HOME": str(scratch),
            "PATH": os.environ.get("PATH", os.defpath),
            "GIT_ATTR_SOURCE": EMPTY_TREE,
        }
        found = self("version").decode().split()[2]
        if tuple(int(part) for part in found.split(".")[:2]) < (2, 40):
            raise SystemExit(f"the checker needs Git 2.40 or later, not {found}")
        self("init", "--quiet")

    def __call__(self, *args: str, cwd: Path | None = None) -> bytes:
        command = ["git", "-c", "core.fsmonitor=false", "-c", "core.symlinks=false"]
        command += args
        return subprocess.run(
            command, cwd=cwd, env=self._environment, check=True, capture_output=True
        ).stdout

    def tree(self, directory: Path) -> str:
        """The tree of the directory's files that no in-tree .gitignore excludes."""
        self._index.unlink(missing_ok=True)
        self("--work-tree", str(directory), "add", "--all", cwd=directory)
        return self("write-tree").decode().strip()

    def diff(self, base: str, tree: str) -> bytes:
        return self(
            "diff", "--binary", "--full-index", "--no-renames", "--no-ext-diff",
            "--no-textconv", "--no-color", base, tree,
        )  # fmt: skip

    def export(self, tree: str, directory: Path) -> None:
        directory.mkdir()
        self("read-tree", tree)
        self("--work-tree", str(directory), "checkout-index", "--all", cwd=directory)


def uv_environment(scratch: Path, wheels: Path | None) -> dict[str, str]:
    """This environment for uv, with this Python and no configuration file: uv
    would read one from any folder above where it runs, which a check in the
    runner's shared /tmp can write. With wheels, offline and installing only
    from them."""
    environment = dict(os.environ, UV_PYTHON=sys.executable, UV_NO_CONFIG="1")
    if wheels is not None:
        environment |= {
            "UV_OFFLINE": "1",
            "UV_NO_INDEX": "1",
            "UV_FIND_LINKS": str(wheels),
            "UV_PYTHON_DOWNLOADS": "never",
            "UV_CACHE_DIR": str(scratch / "uv-cache"),
        }
    return environment


def outcomes(report: Path) -> dict[str, str]:
    """Each case's outcome in a JUnit report, by classname::name."""
    found: dict[str, str] = {}
    for case in ElementTree.parse(report).getroot().iter("testcase"):
        outcome = "passed"
        for tag, name in [("skipped", "skipped"), ("error", "error")]:
            if case.find(tag) is not None:
                outcome = name
        if case.find("failure") is not None:
            outcome = "failed"
        found[f"{case.get('classname')}::{case.get('name')}"] = outcome
    return found


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def check(
    name: str, parcel_desk: Path, wheels: Path | None, checkout: Path
) -> dict[str, str]:
    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory)
        git = Git(scratch)
        fixture = git.tree(parcel_desk)
        base = git.tree(parcel_desk / "app")
        checked = git.tree(checkout)
        patch = git.diff(base, checked).decode()
        candidate = scratch / "candidate"
        git.export(checked, candidate)

        environment = uv_environment(scratch, wheels)
        report = scratch / "report.xml"
        run_check = parcel_desk / "fixtures" / "nickname" / "run_check.py"
        status = subprocess.run(
            [sys.executable, str(run_check), name, str(candidate), str(report)],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode
        cases = outcomes(report) if report.exists() else {}

    if not cases:
        verdict, summary = "inconclusive", f"{name}: no test report"
    else:
        passed = status == 0 and set(cases.values()) == {"passed"}
        verdict = "pass" if passed else "fail"
        lines = [f"{case}: {outcome}" for case, outcome in sorted(cases.items())]
        summary = "\n".join([f"{name}: {verdict}", *lines])[:SUMMARY_LIMIT]
    evidence = {
        "checker": f"briarhedge {version('briarhedge')}",
        "python": platform.python_version(),
        "parcel_desk": fixture,
        "checked": checked,
        "check": name,
        "cases": cases,
    }
    return {
        "message": "checker_response/v1",
        "verdict": verdict,
        "patch": patch,
        "patch_digest": digest(patch.encode()),
        "evidence_digest": digest(json.dumps(evidence, sort_keys=True).encode()),
        "test_summary": summary,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m briarhedge.checker")
    parser.add_argument("--parcel-desk", type=Path, required=True)
    parser.add_argument("--wheels", type=Path)
    parser.add_argument("check")
    args = parser.parse_args(argv)
    answer = check(
        args.check,
        args.parcel_desk.resolve(),
        args.wheels and args.wheels.resolve(),
        Path(os.environ["CHECKOUT"]),
    )
    print(json.dumps(answer))


if __name__ == "__main__":
    main()
