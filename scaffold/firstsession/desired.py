"""What GitHub should look like for a manifest: labels, epics, issues, ruleset and merge settings.

Pure functions and constants only; applying and checking this state happens elsewhere.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from .manifest import Issue, Manifest, Phase

EPIC_LABEL = "epic"
EPIC_DESCRIPTION = "Parent tracking issue for a release phase"
EPIC_COLOR = "5319e7"
AREA_COLOR = "1d76db"
MILESTONE_TITLE = "v1.0.0"
RULESET_NAME = "Protect main"
REQUIRED_CHECKS = ("PR Conventions", "Secret scan")
MERGE_SETTINGS = {"allow_squash_merge": True, "allow_merge_commit": False, "delete_branch_on_merge": True,
                  "squash_merge_commit_title": "PR_TITLE", "squash_merge_commit_message": "COMMIT_MESSAGES"}


@dataclass(frozen=True)
class Label:
    name: str
    description: str
    color: str


def _area_label(area: str) -> str:
    return f"area:{area}"


def _checklist(items) -> str:
    return "".join(f"- [ ] {item}\n" for item in items)


def labels(m: Manifest) -> list[Label]:
    """The epic label first, then one `area:<name>` label per area in manifest order."""
    return [Label(EPIC_LABEL, EPIC_DESCRIPTION, EPIC_COLOR)] + [
        Label(_area_label(a.name), a.description, AREA_COLOR) for a in m.areas]


def epic_title(p: Phase) -> str:
    return f"[{p.version}] {p.name}"


def epic_labels(p: Phase) -> list[str]:
    return [EPIC_LABEL] + [_area_label(a) for a in p.areas]


def epic_body(p: Phase, adr_path: str) -> str:
    return (f"## Goal\n{p.goal}\n\n"
            f"## Exit Criteria\n{_checklist(p.exit_criteria)}\n"
            f"See `docs/ROADMAP.md` and `{adr_path}` for full details.\n")


def issue_labels(i: Issue) -> list[str]:
    return [_area_label(a) for a in i.areas]


def issue_body(i: Issue) -> str:
    """Scope, then acceptance criteria: the scaffold issue's gates first, then any acceptance items."""
    items = list((i.gates or {}).values()) + list(i.acceptance)
    return f"## Scope\n{i.scope}\n\n## Acceptance Criteria\n{_checklist(items)}"


def ruleset(required_approvals: int, template: dict) -> dict:
    """A deep copy of `template` with the pull request rule's approval count set."""
    r = copy.deepcopy(template)
    for rule in r["rules"]:
        if rule["type"] == "pull_request":
            rule["parameters"]["required_approving_review_count"] = required_approvals
    return r
