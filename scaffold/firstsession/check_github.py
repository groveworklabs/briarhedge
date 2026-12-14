"""The readiness check of the process and GitHub items: the gate approvals, and one Result per G- item.

Each item first settles what needs no GitHub read: the manifest, the lock, the recorded pull request, a private
repository. Then it reads. A read that fails marks only that object as unread, and the item carries on. An item
is FAIL if anything was found wrong, otherwise UNVERIFIED if anything could not be read, otherwise PASS. So a
failure already shown stays a failure, and nothing passes that was not read.
"""

from __future__ import annotations

import json
import re
from typing import Callable

from firstsession.apply import SETTINGS_ITEMS, VULN_REPORTING_PRIVATE
from firstsession.check_files import NO_MANIFEST, Result, Status
from firstsession.deliverables import CONFIRMABLE, DELIVERABLES
from firstsession.desired import (MERGE_SETTINGS, MILESTONE_TITLE, REQUIRED_CHECKS, RULESET_NAME, epic_body,
                                  epic_labels, epic_title, issue_body, issue_labels, labels)
from firstsession.github import GhError, GhMissing, GitHub, Response
from firstsession.manifest import Manifest
from firstsession.state import Approval, Approvals, IssueRef, Lock, RepoIdentity

_UNREACHABLE = "GitHub could not be reached"
_NOT_RETURNED = "not returned to this credential"
_NO_MANIFEST = NO_MANIFEST
_NO_ADR = "no docs/adr/0001-*.md to compare epic bodies against"
_NO_PR = "no docs pull request recorded; open it, then run: scaffold/first-session record pr <number>"
_GATE_STEP = ("no recorded approval; record the owner's words with: "
              "scaffold/first-session record gate {gate} --text \"<the owner's words>\"")
_RECORD_PR = "then record the new pull request with: scaffold/first-session record pr <number>"
_BRANCH_STEP = ('head branch "{ref}" does not conform; the owner can create a conforming branch from it with: '
                "gh api -X POST repos/{o}/{r}/git/refs -f ref=refs/heads/docs/first-session -f sha={sha} "
                "and open the pull request from docs/first-session, " + _RECORD_PR)
_BRANCH_STEP_NO_SHA = ('head branch "{ref}" does not conform, and GitHub did not return its head commit; the owner '
                       "can create a branch named docs/first-session from it and open the pull request from "
                       "docs/first-session, " + _RECORD_PR)
_DOCS_BRANCH = re.compile(r"docs/[a-z0-9][a-z0-9._-]*")
_DOCS_TITLE = re.compile(r"docs(\([a-z0-9._-]+\))?!?: .+")
_SECURITY = {"G-SECRET-SCANNING": "secret_scanning", "G-PUSH-PROTECTION": "secret_scanning_push_protection",
             "G-DEPENDABOT-UPDATES": "dependabot_security_updates"}
_FIRST_PHASE, _SCAFFOLD = "v0.1.0", "scaffold"      # lock keys that manifest validation fixes

_Verdict = tuple[Status, str]


def approval_detail(a: Approval) -> str:
    return f'{a.by}: "{a.text}"'


def check_process(approvals: Approvals) -> list[Result]:
    """P-GATE-1 and P-GATE-2: each passes when the owner's approval of the gate is recorded."""
    results = []
    for gate in ("1", "2"):
        a = approvals.gates.get(gate)
        results.append(Result(f"P-GATE-{gate}", Status.PASS, approval_detail(a)) if a else
                       Result(f"P-GATE-{gate}", Status.FAIL, _GATE_STEP.format(gate=gate)))
    return results


def check_github(gh: GitHub | None, m: Manifest | None, repo: RepoIdentity, lock: Lock,
                 unavailable: dict[str, str], pr: int | None, *, adr_path: str | None) -> list[Result]:
    """One Result per G- item, in registry order.

    `pr` is the docs pull request's number, if one is recorded. `adr_path` is the repository's
    docs/adr/0001-<slug>.md, which every epic body must name; None when there is no single such file.
    """
    settings, offline = _read_repository(gh)
    c = _Checker(gh, m, repo, lock, pr, adr_path, settings, offline)
    checks: dict[str, Callable[[_Findings], _Verdict | None]] = {
        "G-LABELS": c.labels, "G-MILESTONE": c.milestone, "G-EPICS": c.epics, "G-SUB-ISSUES": c.sub_issues,
        "G-SCAFFOLD-ISSUE": c.scaffold_issue, "G-RULESET": c.ruleset, "G-MERGE-SETTINGS": c.merge_settings,
        "G-SECRET-SCANNING": lambda f: c.security(f, "G-SECRET-SCANNING"),
        "G-PUSH-PROTECTION": lambda f: c.security(f, "G-PUSH-PROTECTION"),
        "G-DEPENDABOT-ALERTS": c.dependabot_alerts,
        "G-DEPENDABOT-UPDATES": lambda f: c.security(f, "G-DEPENDABOT-UPDATES"),
        "G-VULN-REPORTING": c.vuln_reporting, "G-PR": c.pull_request}
    results = []
    for d in DELIVERABLES:
        if d.group != "github":
            continue
        f = _Findings()
        status, detail = checks[d.id](f) or f.verdict(confirmable=d.id in CONFIRMABLE)
        # A feature recorded as not available reads so while it is absent, off or unreadable; never when it is there
        # and readable but set up wrong, because then GitHub does offer it.
        if d.id in SETTINGS_ITEMS and d.id in unavailable and status in (Status.FAIL, Status.UNVERIFIED) \
                and not f.misconfigured:
            status, detail = Status.NOT_AVAILABLE, unavailable[d.id]
        results.append(Result(d.id, status, detail))
    return results


def _read_repository(gh: GitHub | None) -> tuple[dict, str | None]:
    """The answer to GET repos/{o}/{r} and None; or {} and why no read can be made."""
    if gh is None:
        return {}, _UNREACHABLE
    try:
        r = gh.request("GET", "")
    except (GhMissing, GhError):
        return {}, _UNREACHABLE
    if not r.ok:      # then no other answer can be trusted, a 404 least of all
        return {}, f"the repository answered HTTP {r.status}"
    return (r.data if isinstance(r.data, dict) else {}), None


def _not_created(absent: list[str]) -> list[str]:
    return [f"not created yet: {', '.join(absent)}"] if absent else []


class _Findings:
    """What one item found: problems make it FAIL; otherwise anything unread makes it UNVERIFIED."""

    def __init__(self) -> None:
        self.problems: list[str] = []
        self.unread: dict[str, list[str]] = {}       # why -> what could not be read
        self.misconfigured = False                    # the feature was read, and is there but set up wrong

    def fail(self, *problems: str) -> None:
        self.problems.extend(problems)

    def wrong(self, *problems: str) -> None:
        """Problems with a feature that was read and is there: it fails even where it is recorded as not available."""
        self.fail(*problems)
        self.misconfigured = True

    def cannot_read(self, what: str, why: str) -> None:
        whats = self.unread.setdefault(why, [])
        if what not in whats:
            whats.append(what)

    def verdict(self, *, confirmable: bool) -> _Verdict:
        unread = "; ".join(f"could not read {', '.join(whats)} ({why})" for why, whats in self.unread.items())
        if self.problems:
            return Status.FAIL, "; ".join(self.problems + ([unread] if unread else []))
        if unread:
            return Status.UNVERIFIED, unread + ("; the owner must confirm" if confirmable else "")
        return Status.PASS, ""


class _Checker:
    """The checks, one method per item. Each records into its _Findings and returns None, or returns a verdict
    that needs no findings (NOT AVAILABLE)."""

    def __init__(self, gh: GitHub | None, m: Manifest | None, repo: RepoIdentity, lock: Lock, pr: int | None,
                 adr_path: str | None, settings: dict, offline: str | None):
        self.gh, self.m, self.repo, self.lock, self.pr, self.adr_path = gh, m, repo, lock, pr, adr_path
        self.settings = settings                                   # the answer to GET repos/{o}/{r}
        self.offline = offline                                     # why no read can be made, if so
        self.security_and_analysis = settings.get("security_and_analysis")
        # Admin read is demonstrated only by both: some credentials see security_and_analysis without it.
        self.admin = (settings.get("permissions") or {}).get("admin") is True and \
            self.security_and_analysis is not None
        self.links: dict[int, set[int]] = {}

    # -- reading -------------------------------------------------------------

    def read(self, f: _Findings, what: str, path: str, *, missing: tuple[int, ...] = (), every_page: bool = False,
             params: dict[str, str] | None = None) -> Response | None:
        """The answer when it is 2xx or its status is in `missing`; otherwise None, with `what` recorded as unread."""
        if self.offline:
            f.cannot_read(what, self.offline)
            return None
        try:
            r = self.gh.get_all(path, params) if every_page else self.gh.request("GET", path)
        except (GhMissing, GhError):
            f.cannot_read(what, _UNREACHABLE)
            return None
        if r.ok or r.status in missing:
            return r
        f.cannot_read(what, f"HTTP {r.status}")
        return None

    def linked(self, f: _Findings, epic: IssueRef) -> set[int] | None:
        """The numbers of the epic's sub-issues (none if the epic is gone), or None if they could not be read."""
        if epic.number not in self.links:
            r = self.read(f, f"the sub-issues of #{epic.number}", f"issues/{epic.number}/sub_issues",
                          missing=(404, 410), every_page=True)
            if r is None:
                return None
            self.links[epic.number] = {i["number"] for i in r.data} if r.ok else set()
        return self.links[epic.number]

    def check_issue(self, f: _Findings, ref: IssueRef, title: str, is_body: Callable[[str], bool],
                    wanted_labels: list[str]) -> None:
        r = self.read(f, f"issue #{ref.number}", f"issues/{ref.number}", missing=(404, 410))
        if r is None:
            return
        if not r.ok:
            f.fail(f"#{ref.number} not found")
            return
        issue = r.data
        if issue.get("title") != title:
            f.fail(f"#{ref.number} has a different title")
        if not is_body(issue.get("body") or ""):
            f.fail(f"#{ref.number} has a different body")
        if (issue.get("milestone") or {}).get("number") != self.lock.milestone:
            f.fail(f"#{ref.number} is not in milestone {MILESTONE_TITLE}")
        names = {label.get("name") for label in issue.get("labels") or []}
        lacking = [name for name in wanted_labels if name not in names]
        if lacking:
            f.fail(f"#{ref.number} lacks the labels {', '.join(lacking)}")

    # -- the issues side -----------------------------------------------------

    def labels(self, f: _Findings) -> None:
        if self.m is None:
            f.fail(_NO_MANIFEST)
            return
        r = self.read(f, "the labels", "labels", every_page=True)
        if r is None:
            return
        have = {label["name"]: label for label in r.data}
        for label in labels(self.m):
            if label.name not in have:
                f.fail(f'no label "{label.name}"')
            elif have[label.name].get("description") != label.description:
                f.fail(f'label "{label.name}" has a different description')

    def milestone(self, f: _Findings) -> None:
        number = self.lock.milestone
        if self.m is None:
            f.fail(_NO_MANIFEST)
            return
        if number is None:
            f.fail(*_not_created(["milestone"]))
            return
        r = self.read(f, "the milestones", "milestones", every_page=True, params={"state": "all"})
        if r is None:
            return
        found = next((ms for ms in r.data if ms.get("number") == number), None)
        if found is None:
            f.fail(f"milestone #{number} not found")
            return
        if found.get("title") != MILESTONE_TITLE:
            f.fail(f'milestone #{number} is titled "{found.get("title")}", not "{MILESTONE_TITLE}"')
        if found.get("description") != self.m.milestone_description:
            f.fail(f"milestone #{number} has a different description")

    def epics(self, f: _Findings) -> None:
        if self.m is None or self.adr_path is None:     # F-ADR reports a missing decision record itself
            f.fail(_NO_MANIFEST if self.m is None else _NO_ADR)
            return
        absent = ["milestone"] if self.lock.milestone is None else []
        f.fail(*_not_created(absent + [p.version for p in self.m.phases if p.version not in self.lock.issues]))
        for p in self.m.phases:
            ref = self.lock.issues.get(p.version)
            if ref is not None:
                self.check_issue(f, ref, epic_title(p), lambda body: body == epic_body(p, self.adr_path),
                                 epic_labels(p))

    def sub_issues(self, f: _Findings) -> None:
        if self.m is None:
            f.fail(_NO_MANIFEST)
            return
        absent = ["milestone"] if self.lock.milestone is None else []
        for p in self.m.phases:       # the epic is needed to check the links
            absent += [key for key in (p.version, *(i.key for i in p.issues)) if key not in self.lock.issues]
        f.fail(*_not_created(absent))
        for p in self.m.phases:
            epic = self.lock.issues.get(p.version)
            linked = self.linked(f, epic) if epic is not None else None
            for i in p.issues:
                ref = self.lock.issues.get(i.key)
                if ref is None:
                    continue
                self.check_issue(f, ref, i.title, lambda body: body == issue_body(i), issue_labels(i))
                if linked is not None and ref.number not in linked:
                    f.fail(f"#{ref.number} is not linked under #{epic.number}")

    def scaffold_issue(self, f: _Findings) -> None:
        epic, child = self.lock.issues.get(_FIRST_PHASE), self.lock.issues.get(_SCAFFOLD)
        absent = [key for key, ref in ((_FIRST_PHASE, epic), (_SCAFFOLD, child)) if ref is None]
        if absent:
            f.fail(*_not_created(absent))
            return
        linked = self.linked(f, epic)
        if linked is not None and child.number not in linked:
            f.fail(f"#{child.number} is not linked under #{epic.number}")

    # -- the settings side ---------------------------------------------------

    def ruleset(self, f: _Findings) -> None:
        if self.m is None:
            f.fail(_NO_MANIFEST)
            return
        listed = self.read(f, "the rulesets", "rulesets", every_page=True)      # "none" is 200 [], not 404
        if listed is None:
            return
        named = [r for r in listed.data if r.get("name") == RULESET_NAME]
        if not named:
            f.fail(f'no ruleset named "{RULESET_NAME}"')
            return
        ruleset_id = min(named, key=lambda r: r["id"])["id"]
        stored = self.read(f, f"ruleset {ruleset_id}", f"rulesets/{ruleset_id}")
        if stored is None:
            return
        gap = self.ruleset_gap(stored.data, self.m.project.required_approvals)
        if gap:
            f.wrong(gap)

    def ruleset_gap(self, r: dict, approvals: int) -> str:
        """The first thing the ruleset lacks, or ""."""
        rules: dict[str, dict] = {}
        for rule in r.get("rules") or []:
            rules.setdefault(rule.get("type"), rule.get("parameters") or {})
        ref_name = (r.get("conditions") or {}).get("ref_name") or {}
        default_branch = {"~DEFAULT_BRANCH", f"refs/heads/{self.repo.default_branch}"}
        review, checks = rules.get("pull_request", {}), rules.get("required_status_checks", {})
        contexts = {c.get("context") for c in checks.get("required_status_checks") or []}
        count = review.get("required_approving_review_count")
        requirements = [
            (r.get("enforcement") == "active", f'not active (enforcement is "{r.get("enforcement")}")'),
            (not default_branch.isdisjoint(ref_name.get("include") or []), "does not include the default branch"),
            (default_branch.isdisjoint(ref_name.get("exclude") or []), "excludes the default branch"),
            ("deletion" in rules, "no deletion rule"),
            ("non_fast_forward" in rules, "no non_fast_forward rule"),
            ("required_linear_history" in rules, "no required_linear_history rule"),
            ("pull_request" in rules, "no pull_request rule"),
            (review.get("required_review_thread_resolution") is True,
             "the pull_request rule does not require conversation resolution"),
            (count == approvals, f"the pull_request rule's required approval count is {count}, not {approvals}"),
            ("required_status_checks" in rules, "no required_status_checks rule"),
            (checks.get("strict_required_status_checks_policy") is True,
             "the required_status_checks rule is not strict"),
            *((context in contexts, f'the required_status_checks rule does not require "{context}"')
              for context in REQUIRED_CHECKS)]
        return next((what for met, what in requirements if not met), "")

    def merge_settings(self, f: _Findings) -> None:
        for key, value in MERGE_SETTINGS.items():
            if self.offline:
                f.cannot_read(key, self.offline)
            elif self.settings.get(key) is None:
                f.cannot_read(key, _NOT_RETURNED)
            elif self.settings[key] != value:
                f.wrong(f"{key} is {json.dumps(self.settings[key])}, expected {json.dumps(value)}")

    def security(self, f: _Findings, id: str) -> None:
        feature = _SECURITY[id]
        status = ((self.security_and_analysis or {}).get(feature) or {}).get("status")
        if self.offline or status is None:
            f.cannot_read(feature, self.offline or _NOT_RETURNED)
        elif status != "enabled":
            f.fail(f'GitHub reports {feature} as "{status}"')

    def dependabot_alerts(self, f: _Findings) -> None:
        r = self.read(f, "Dependabot alerts", "vulnerability-alerts", missing=(404,))
        if r is None or r.status == 204:
            return
        if r.status == 404 and self.admin:      # GitHub documents this 404 as "not enabled"
            f.fail("Dependabot alerts are not enabled")
        else:
            f.cannot_read("Dependabot alerts", f"HTTP {r.status}")

    def vuln_reporting(self, f: _Findings) -> _Verdict | None:
        if self.repo.private:
            return Status.NOT_AVAILABLE, VULN_REPORTING_PRIVATE
        r = self.read(f, "private vulnerability reporting", "private-vulnerability-reporting")   # "off" is 200
        if r is None:
            return None
        enabled = r.data.get("enabled") if isinstance(r.data, dict) else None
        if enabled is False:
            f.fail("private vulnerability reporting is not enabled")
        elif enabled is not True:
            f.cannot_read("private vulnerability reporting", "GitHub's answer has no enabled value")
        return None

    # -- the pull request ----------------------------------------------------

    def pull_request(self, f: _Findings) -> None:
        if self.pr is None:
            f.fail(_NO_PR)
            return
        r = self.read(f, f"pull request #{self.pr}", f"pulls/{self.pr}", missing=(404,))
        if r is None:
            return
        if not r.ok:
            f.fail(f"pull request #{self.pr} not found")
            return
        pull = r.data
        if pull.get("state") != "open":
            f.fail(f"pull request #{self.pr} is {pull.get('state')}")
        base = (pull.get("base") or {}).get("ref")
        if base != self.repo.default_branch:
            f.fail(f'the base branch is "{base}", not the default branch "{self.repo.default_branch}"')
        head = pull.get("head") or {}
        ref, sha = head.get("ref") or "", head.get("sha")
        if not _DOCS_BRANCH.fullmatch(ref):
            f.fail((_BRANCH_STEP if sha else _BRANCH_STEP_NO_SHA).format(ref=ref, o=self.repo.owner,
                                                                         r=self.repo.name, sha=sha))
        title = pull.get("title") or ""
        if not _DOCS_TITLE.match(title):
            f.fail(f'title "{title}" is not a Conventional Commit docs title, such as "docs: <summary>"')
