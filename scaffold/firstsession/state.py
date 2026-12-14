"""The session state: repository identity, lock, approvals and unavailable features, as JSON files."""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from firstsession.paths import Paths


class NotInitialised(Exception):
    """The session has no repository identity yet."""


@dataclass
class RepoIdentity:
    owner: str
    name: str
    private: bool
    default_branch: str

    @property
    def html_url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"


@dataclass
class IssueRef:
    number: int
    id: int


@dataclass
class Lock:
    milestone: int | None = None
    issues: dict[str, IssueRef] = field(default_factory=dict)
    pr: int | None = None


@dataclass
class Approval:
    text: str
    by: str
    at: str


@dataclass
class Approvals:
    gates: dict[str, Approval] = field(default_factory=dict)
    confirmations: dict[str, Approval] = field(default_factory=dict)


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def load_repo(p: Paths) -> RepoIdentity:
    if not p.repo.is_file():
        raise NotInitialised("not initialised; run: scaffold/first-session init")
    return RepoIdentity(**_read(p.repo))


def save_repo(p: Paths, r: RepoIdentity) -> None:
    _write(p.repo, asdict(r))


def load_lock(p: Paths) -> Lock:
    if not p.lock.is_file():
        return Lock()
    data = _read(p.lock)
    issues = {key: IssueRef(**ref) for key, ref in data.get("issues", {}).items()}
    return Lock(data.get("milestone"), issues, data.get("pr"))


def save_lock(p: Paths, lock: Lock) -> None:
    _write(p.lock, asdict(lock))


def load_approvals(p: Paths) -> Approvals:
    if not p.approvals.is_file():
        return Approvals()
    data = _read(p.approvals)
    return Approvals({k: Approval(**v) for k, v in data.get("gates", {}).items()},
                     {k: Approval(**v) for k, v in data.get("confirmations", {}).items()})


def save_approvals(p: Paths, a: Approvals) -> None:
    _write(p.approvals, asdict(a))


def load_unavailable(p: Paths) -> dict[str, str]:
    if not p.unavailable.is_file():
        return {}
    return dict(_read(p.unavailable))


def save_unavailable(p: Paths, u: dict[str, str]) -> None:
    _write(p.unavailable, u)
