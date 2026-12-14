"""The readiness check: one Result per deliverable, with the owner's confirmations laid over them.

Status and Result are re-exported from check_files.
"""

from __future__ import annotations

import dataclasses

from firstsession.apply import find_adr
from firstsession.check_files import Result, Status, check_files
from firstsession.check_github import approval_detail, check_github, check_process
from firstsession.deliverables import CONFIRMABLE
from firstsession.git import Git
from firstsession.github import GitHub
from firstsession.manifest import Manifest, ManifestError, load
from firstsession.paths import Paths
from firstsession.state import load_approvals, load_lock, load_repo, load_unavailable

__all__ = ["Result", "Status", "blocking", "exit_code", "run"]


def run(paths: Paths, gh: GitHub | None, *, pr: int | None = None) -> list[Result]:
    """Exactly one Result per DELIVERABLES entry, in order. `pr` defaults to the number in the lock.

    An UNVERIFIED result of a repository setting (CONFIRMABLE) whose ID has a recorded owner confirmation becomes
    CONFIRMED with the owner's words; nothing else is changed by a confirmation. Raises NotInitialised without a
    repository identity.
    """
    repo = load_repo(paths)
    m = _manifest(paths)
    lock, approvals, unavailable = load_lock(paths), load_approvals(paths), load_unavailable(paths)
    tracked = Git(paths.root).ls_files()
    results = (check_process(approvals) + check_files(paths, m, repo, lock, unavailable, tracked)
               + check_github(gh, m, repo, lock, unavailable, lock.pr if pr is None else pr,
                              adr_path=find_adr(paths)))
    return [dataclasses.replace(r, status=Status.CONFIRMED, detail=approval_detail(approvals.confirmations[r.id]))
            if r.status is Status.UNVERIFIED and r.id in CONFIRMABLE and r.id in approvals.confirmations else r
            for r in results]


def exit_code(results: list[Result]) -> int:
    """1 if any result is FAIL, else 0."""
    return 1 if any(r.status is Status.FAIL for r in results) else 0


def blocking(results: list[Result]) -> list[Result]:
    """The FAIL and UNVERIFIED results: what stands between the session and `finish`."""
    return [r for r in results if r.status in (Status.FAIL, Status.UNVERIFIED)]


def _manifest(paths: Paths) -> Manifest | None:
    """The roadmap manifest, or None when it is missing or invalid."""
    if not paths.manifest.is_file():
        return None
    try:
        return load(paths.manifest)
    except ManifestError:
        return None
