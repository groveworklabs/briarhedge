"""The readiness report, as text for a terminal and as Markdown for a pull request or a job summary."""

from __future__ import annotations

from firstsession.check_files import Result, Status
from firstsession.deliverables import by_id
from firstsession.state import RepoIdentity

_GROUPS = (("process", "Process"), ("files", "Files"), ("github", "GitHub"))
_COUNTED = ((Status.PASS, "passed"), (Status.FAIL, "failed"), (Status.NOT_AVAILABLE, "not available"),
            (Status.UNVERIFIED, "unverified"), (Status.CONFIRMED, "confirmed by owner"))


def summary(results: list[Result]) -> str:
    """For example "29 passed, 1 failed, 0 not available, 2 unverified, 3 confirmed by owner"."""
    return ", ".join(f"{sum(r.status is status for r in results)} {label}" for status, label in _COUNTED)


def text(results: list[Result], repo: RepoIdentity) -> str:
    lines = [f"First-session readiness of {repo.owner}/{repo.name}"]
    for group, heading in _GROUPS:
        members = [r for r in results if by_id(r.id).group == group]
        if members:
            lines += ["", heading]
        for r in members:
            line = f"  {r.status.value:<18}  {r.id}  {by_id(r.id).title}"
            lines.append(f"{line} — {r.detail}" if r.detail else line)
    return "\n".join(lines + ["", f"Summary: {summary(results)}"])


def markdown(results: list[Result], repo: RepoIdentity) -> str:
    rows = [f"| {r.status.value} | `{r.id}` | {_cell(by_id(r.id).title)} | {_cell(r.detail)} |" for r in results]
    return "\n".join(["### First-session readiness", "", f"Summary: {summary(results)}", "",
                      "| Result | ID | Deliverable | Detail |", "| :--- | :--- | :--- | :--- |", *rows])


def _cell(value: str) -> str:
    """`value` made safe for one table cell."""
    return " ".join(value.replace("|", "\\|").splitlines())
