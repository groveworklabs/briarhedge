"""Plan and apply: bring GitHub in line with the manifest, idempotently.

The issues side reconciles the labels, the v1.0.0 milestone, one epic per phase with its sub-issues,
and the sub-issue links. The settings side reconciles the Protect main ruleset, the merge settings
and the security features, and gives the owner a command and a settings-page path for each step
GitHub refuses. A feature GitHub declines because the repository's plan does not offer it is not
available, which is not a refusal. Neither side closes or deletes anything.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import quote

from .desired import (MERGE_SETTINGS, MILESTONE_TITLE, RULESET_NAME, epic_body, epic_labels, epic_title,
                      issue_body, issue_labels, labels, ruleset)
from .github import GitHub, Response
from .manifest import Manifest
from .paths import Paths
from .state import (IssueRef, Lock, RepoIdentity, load_lock, load_unavailable, save_lock,
                    save_unavailable)

APPLY_COMMAND = "scaffold/first-session apply"
APPLY_UI = "Run this command yourself with a credential that can create issues, labels and milestones."
ADR_PLACEHOLDER = "docs/adr/0001-<slug>.md"
VULN_REPORTING_PRIVATE = "Private vulnerability reporting is only offered on public repositories."

# What the owner runs, or does in the settings pages, when a settings write is refused; "{o}/{r}" is
# the repository.
OWNER_STEPS = {
    "G-RULESET": (
        "gh api -X POST repos/{o}/{r}/rulesets --input scaffold/session/protect-main.json",
        "Settings → Rules → Rulesets → New ruleset → Import a ruleset, and choose "
        "scaffold/session/protect-main.json"),
    "G-MERGE-SETTINGS": (
        "gh api -X PATCH repos/{o}/{r} -F allow_squash_merge=true -F allow_merge_commit=false "
        "-F delete_branch_on_merge=true -f squash_merge_commit_title=PR_TITLE "
        "-f squash_merge_commit_message=COMMIT_MESSAGES",
        "Settings → General → Pull Requests: allow squash merging and set its default commit message to "
        "\"Pull request title and commit details\", turn off \"Allow merge commits\", and turn on "
        "\"Automatically delete head branches\""),
    "G-SECRET-SCANNING": (
        "gh api -X PATCH repos/{o}/{r} -f 'security_and_analysis[secret_scanning][status]=enabled' "
        "-f 'security_and_analysis[secret_scanning_push_protection][status]=enabled'",
        "Settings → Advanced Security: enable secret scanning and push protection"),
    "G-DEPENDABOT-ALERTS": (
        "gh api -X PUT repos/{o}/{r}/vulnerability-alerts",
        "Settings → Advanced Security: enable Dependabot alerts"),
    "G-DEPENDABOT-UPDATES": (
        "gh api -X PUT repos/{o}/{r}/automated-security-fixes",
        "Settings → Advanced Security: enable Dependabot security updates"),
    "G-VULN-REPORTING": (
        "gh api -X PUT repos/{o}/{r}/private-vulnerability-reporting",
        "Settings → Advanced Security: enable private vulnerability reporting"),
    "F-CODEQL": (
        "gh api repos/{o}/{r}/code-scanning/alerts",
        "Settings → Advanced Security: see whether code scanning is offered to this repository"),
}
CODE_SCANNING_UNREAD = (
    "reading code scanning was refused ({answer}). Ask the owner to check whether code scanning is available to "
    "this repository; if GitHub tells them it is not, record its answer with: scaffold/first-session record "
    "unavailable F-CODEQL --text \"<GitHub's message>\", and remove .github/workflows/codeql.yml as the playbook says")
# When the Protect main ruleset exists and updating it is refused; "{id}" is the ruleset's id.
RULESET_UPDATE_STEP = (
    "gh api -X PUT repos/{o}/{r}/rulesets/{id} --input scaffold/session/protect-main.json",
    "Settings → Rules → Rulesets → Protect main: change it to match scaffold/session/protect-main.json")
# Every ID that can be not available: the settings side settles each, and `record unavailable` takes only these.
SETTINGS_ITEMS = ("G-RULESET", "G-MERGE-SETTINGS", "G-SECRET-SCANNING", "G-PUSH-PROTECTION",
                  "G-DEPENDABOT-ALERTS", "G-DEPENDABOT-UPDATES", "G-VULN-REPORTING", "F-CODEQL")
# The items a refusal leaves unsettled, by the ID it is reported under.
_UNSETTLED_BY = {"G-SECRET-SCANNING": ("G-SECRET-SCANNING", "G-PUSH-PROTECTION")}

# On the fixed settings paths a 404 means the same as 401 or 403: not for this credential.
_SETTINGS_REFUSED = (401, 403, 404)
_RULESET_FIELDS = ("name", "enforcement", "conditions", "rules")
_LIST_KEYS = ("type", "context")    # rules are matched by type, status checks by context


@dataclass(frozen=True)
class Action:
    kind: str    # "create" | "update" | "link" | "set"
    target: str


@dataclass(frozen=True)
class Refusal:
    item: str    # a deliverable ID
    what: str
    command: str
    ui: str


@dataclass
class Outcome:
    actions: list[Action] = field(default_factory=list)
    refusals: list[Refusal] = field(default_factory=list)
    unavailable: dict[str, str] = field(default_factory=dict)
    orphans: list[str] = field(default_factory=list)


class ApplyError(Exception):
    """GitHub answered with an unexpected status; the message names the step and the response."""


class _Refused(Exception):
    """A write was refused (401 or 403)."""

    def __init__(self, refusal: Refusal):
        super().__init__(refusal.what)
        self.refusal = refusal


@dataclass(frozen=True)
class _Wanted:
    key: str
    title: str
    body: str
    labels: list[str]


def _describe(r: Response) -> str:
    return f"HTTP {r.status}: {r.message or json.dumps(r.data)}"


def _number(issue: dict) -> int:
    return issue["number"]


class _IssueSide:
    def __init__(self, gh: GitHub, m: Manifest, lock: Lock, adr_path: str, dry_run: bool,
                 save: Callable[[Lock], None]):
        self.gh = gh
        self.m = m
        self.lock = lock
        self.adr_path = adr_path
        self.dry_run = dry_run
        self.save = save
        self.known = {label.name for label in labels(m)}
        self.adoptable: dict[str, dict] | None = None
        self.out = Outcome()

    # -- requests ------------------------------------------------------------

    def _check(self, step: str, r: Response) -> Any:
        if not r.ok:
            raise ApplyError(f"{step}: {_describe(r)}")
        return r.data

    def _read(self, step: str, path: str) -> Any:
        return self._check(step, self.gh.request("GET", path))

    def _read_all(self, step: str, path: str, params: dict[str, str] | None = None) -> list:
        return self._check(step, self.gh.get_all(path, params))

    def _write(self, item: str, action: Action, method: str, path: str, body: dict) -> Any:
        """Make the write and record its action; in a dry run only record it and return None."""
        if self.dry_run:
            self.out.actions.append(action)
            return None
        r = self.gh.request(method, path, body)
        step = f"{action.kind} {action.target}"
        if r.refused:
            raise _Refused(Refusal(item, f"{step} was refused ({_describe(r)})", APPLY_COMMAND, APPLY_UI))
        data = self._check(step, r)
        self.out.actions.append(action)
        return data

    # -- steps ---------------------------------------------------------------

    def sync_labels(self) -> None:
        have = {label["name"]: label for label in self._read_all("list labels", "labels")}
        for label in labels(self.m):
            current = have.get(label.name)
            target = f'label "{label.name}"'
            if current is None:
                self._write("G-LABELS", Action("create", target), "POST", "labels",
                            {"name": label.name, "description": label.description, "color": label.color})
            elif current.get("description") != label.description or \
                    (current.get("color") or "").lower() != label.color:
                self._write("G-LABELS", Action("update", target), "PATCH", f"labels/{quote(label.name, safe='')}",
                            {"description": label.description, "color": label.color})

    def sync_milestone(self) -> None:
        listed = self._read_all("list milestones", "milestones", {"state": "all"})
        current = min((ms for ms in listed if ms["title"] == MILESTONE_TITLE), key=_number, default=None)
        target = f'milestone "{MILESTONE_TITLE}"'
        description = self.m.milestone_description
        if current is None:
            current = self._write("G-MILESTONE", Action("create", target), "POST", "milestones",
                                  {"title": MILESTONE_TITLE, "description": description})
        elif current.get("description") != description:
            self._write("G-MILESTONE", Action("update", target), "PATCH", f"milestones/{current['number']}",
                        {"description": description})
        number = current["number"] if current else None    # None only in a dry run
        if self.lock.milestone != number:
            self.lock.milestone = number
            self.save(self.lock)

    def wanted(self) -> list[_Wanted]:
        """Each phase's epic followed by its sub-issues, in manifest order."""
        out = []
        for p in self.m.phases:
            out.append(_Wanted(p.version, epic_title(p), epic_body(p, self.adr_path), epic_labels(p)))
            out += [_Wanted(i.key, i.title, issue_body(i), issue_labels(i)) for i in p.issues]
        return out

    def sync_issue(self, w: _Wanted) -> None:
        ref = self.lock.issues.get(w.key)
        issue = self._read(f"read issue #{ref.number}", f"issues/{ref.number}") if ref else self._adopt(w.title)
        if issue is None:
            created = self._write("G-EPICS", Action("create", f'issue "{w.title}"'), "POST", "issues",
                                  {"title": w.title, "body": w.body, "milestone": self.lock.milestone,
                                   "labels": w.labels})
            if created is not None:
                self._remember(w.key, created)
            return
        if ref is None:
            self._remember(w.key, issue)
        changes = self._changes(issue, w)
        if changes:
            self._write("G-EPICS", Action("update", f'issue "{w.title}"'), "PATCH", f"issues/{issue['number']}",
                        changes)

    def _adopt(self, title: str) -> dict | None:
        """An issue in the milestone, not a pull request and not in the lock, titled exactly `title`."""
        if self.lock.milestone is None:
            return None
        if self.adoptable is None:
            listed = self._read_all("list issues in the milestone", "issues",
                                    {"milestone": str(self.lock.milestone), "state": "all"})
            taken = {ref.number for ref in self.lock.issues.values()}
            self.adoptable = {}
            for issue in sorted(listed, key=_number):
                if "pull_request" not in issue and issue["number"] not in taken:
                    self.adoptable.setdefault(issue["title"], issue)
        return self.adoptable.pop(title, None)

    def _remember(self, key: str, issue: dict) -> None:
        self.lock.issues[key] = IssueRef(issue["number"], issue["id"])
        self.save(self.lock)

    def _changes(self, issue: dict, w: _Wanted) -> dict:
        """The fields to PATCH; labels the manifest does not know about are kept."""
        names = [label["name"] for label in issue.get("labels") or []]
        changes: dict[str, Any] = {}
        if issue.get("title") != w.title:
            changes["title"] = w.title
        if issue.get("body") != w.body:
            changes["body"] = w.body
        if (issue.get("milestone") or {}).get("number") != self.lock.milestone:
            changes["milestone"] = self.lock.milestone
        if {n for n in names if n in self.known} != set(w.labels):
            changes["labels"] = w.labels + [n for n in names if n not in self.known]
        return changes

    def sync_links(self) -> None:
        for p in self.m.phases:
            epic = self.lock.issues.get(p.version)
            linked = set()
            if epic is not None:
                linked = {i["id"] for i in self._read_all(f"list sub-issues of #{epic.number}",
                                                           f"issues/{epic.number}/sub_issues")}
            for i in p.issues:
                child = self.lock.issues.get(i.key)
                if child is not None and child.id in linked:
                    continue
                action = Action("link", f'"{i.title}" under "{epic_title(p)}"')
                if self.dry_run:    # the epic or the sub-issue may not exist yet
                    self.out.actions.append(action)
                    continue
                # The lock owns the issue, so it moves here from any epic it was under before.
                self._write("G-EPICS", action, "POST", f"issues/{epic.number}/sub_issues",
                            {"sub_issue_id": child.id, "replace_parent": True})

    def find_orphans(self) -> None:
        keys = {p.version for p in self.m.phases} | {i.key for p in self.m.phases for i in p.issues}
        for key, ref in self.lock.issues.items():
            if key not in keys:
                issue = self._read(f"read issue #{ref.number}", f"issues/{ref.number}")
                self.out.orphans.append(f"#{ref.number} {issue['title']}")


def reconcile_issues(gh: GitHub, m: Manifest, lock: Lock, adr_path: str, *,
                     dry_run: bool, save: Callable[[Lock], None]) -> Outcome:
    """Labels, milestone, each phase's epic and sub-issues, then the links; `save(lock)` after each change.

    A refused write stops the issue work and is reported as a Refusal. With `dry_run`, only GET requests
    are made, `lock` is left untouched and the actions say what would be done.
    """
    side = _IssueSide(gh, m, copy.deepcopy(lock) if dry_run else lock, adr_path, dry_run,
                      (lambda _: None) if dry_run else save)
    try:
        side.sync_labels()
        side.sync_milestone()
        for w in side.wanted():
            side.sync_issue(w)
        side.sync_links()
    except _Refused as refused:
        side.out.refusals.append(refused.refusal)
    side.find_orphans()
    return side.out


def _secret_scanning_body() -> dict:
    return {"security_and_analysis": {"secret_scanning": {"status": "enabled"},
                                      "secret_scanning_push_protection": {"status": "enabled"}}}


def _matches(sent: Any, stored: Any) -> bool:
    """True when every value in `sent` equals `stored` at the same place.

    Fields only `stored` has are ignored. A list of objects that all carry a `type` (rules) or a
    `context` (status checks) is matched by that key, not by position; any other list must be equal.
    """
    if isinstance(sent, dict):
        return isinstance(stored, dict) and all(k in stored and _matches(v, stored[k]) for k, v in sent.items())
    if isinstance(sent, list) and sent and all(isinstance(x, dict) for x in sent):
        key = next((k for k in _LIST_KEYS if all(k in x for x in sent)), None)
        if key is not None:
            if not isinstance(stored, list):
                return False
            by_key = {x.get(key): x for x in stored if isinstance(x, dict)}
            return all(x[key] in by_key and _matches(x, by_key[x[key]]) for x in sent)
    return sent == stored


class _SettingsSide:
    def __init__(self, gh: GitHub, repo: RepoIdentity, dry_run: bool):
        self.gh = gh
        self.repo = repo
        self.dry_run = dry_run
        self.out = Outcome()

    # -- requests ------------------------------------------------------------

    def _read(self, step: str, path: str) -> Response | None:
        """The response, or None when the read was refused and the state is unknown."""
        r = self.gh.request("GET", path)
        if r.status in _SETTINGS_REFUSED:
            return None
        if not r.ok:
            raise ApplyError(f"{step}: {_describe(r)}")
        return r

    def _refuse(self, item: str, what: str, owner_step: tuple[str, str] | None = None) -> None:
        """Add a Refusal for `item` with its owner step (by default OWNER_STEPS[item]) filled in."""
        command, ui = (text.replace("{o}/{r}", f"{self.repo.owner}/{self.repo.name}")
                       for text in owner_step or OWNER_STEPS[item])
        self.out.refusals.append(Refusal(item, what, command, ui))

    def _declined_for_the_plan(self, r: Response) -> bool:
        """On a private repository, a 403 or 422 whose message mentions upgrading or making the repository public:
        GitHub does not offer the feature to this repository on its plan."""
        message = r.message.lower()
        return self.repo.private and r.status in (403, 422) and ("upgrade" in message or "public" in message)

    def _write(self, item: str, action: Action, method: str, path: str, body: dict | None = None, *,
               unavailable_on_422: tuple[str, ...] = (), plan_gated: bool = False,
               owner_step: tuple[str, str] | None = None) -> bool:
        """Make the write and record its action; in a dry run only record it. True when it was refused.

        With `plan_gated`, GitHub declining the write for the repository's plan marks `item` as not available,
        with GitHub's message. Otherwise a refused write adds a Refusal for `item`, with `owner_step` if given.
        A 422 marks each of `unavailable_on_422` as not available, with GitHub's message.
        """
        if self.dry_run:
            self.out.actions.append(action)
            return False
        r = self.gh.request(method, path, body)
        step = f"{action.kind} {action.target}"
        if plan_gated and self._declined_for_the_plan(r):
            self.out.unavailable[item] = r.message
            return False
        if r.status in _SETTINGS_REFUSED:
            self._refuse(item, f"{step} was refused ({_describe(r)})", owner_step)
            return True
        if r.status == 422 and unavailable_on_422:
            for unavailable in unavailable_on_422:
                self.out.unavailable[unavailable] = r.message or _describe(r)
            return False
        if not r.ok:
            raise ApplyError(f"{step}: {_describe(r)}")
        self.out.actions.append(action)
        return False

    # -- steps ---------------------------------------------------------------

    def sync_ruleset(self, desired: dict) -> None:
        listed = self._read("list rulesets", "rulesets")
        named = [r for r in (listed.data if listed else []) if r.get("name") == RULESET_NAME]
        current = min(named, key=lambda r: r["id"], default=None)
        target = f'ruleset "{RULESET_NAME}"'
        if current is None:
            self._write("G-RULESET", Action("create", target), "POST", "rulesets", desired, plan_gated=True)
            return
        ruleset_id = current["id"]
        stored = self._read(f"read ruleset {ruleset_id}", f"rulesets/{ruleset_id}")
        sent = {k: desired[k] for k in _RULESET_FIELDS}
        if stored is None or not _matches(sent, stored.data):
            update = tuple(text.replace("{id}", str(ruleset_id)) for text in RULESET_UPDATE_STEP)
            self._write("G-RULESET", Action("update", target), "PUT", f"rulesets/{ruleset_id}", desired,
                        plan_gated=True, owner_step=update)

    def sync_repository_settings(self) -> None:
        """Merge settings, secret scanning with push protection, Dependabot alerts and security updates."""
        read = self._read("read the repository settings", "")
        settings = (read.data if read else None) or {}
        security = settings.get("security_and_analysis") or {}

        def enabled(feature: str) -> bool:
            return (security.get(feature) or {}).get("status") == "enabled"

        if any(settings.get(k) != v for k, v in MERGE_SETTINGS.items()):
            self._write("G-MERGE-SETTINGS", Action("set", "merge settings"), "PATCH", "", dict(MERGE_SETTINGS))
        if not (enabled("secret_scanning") and enabled("secret_scanning_push_protection")):
            self._write("G-SECRET-SCANNING", Action("set", "secret scanning and push protection"), "PATCH", "",
                        _secret_scanning_body(), unavailable_on_422=("G-SECRET-SCANNING", "G-PUSH-PROTECTION"))
        alerts = self._read("read Dependabot alerts", "vulnerability-alerts")
        alerts_refused = False
        if alerts is None or alerts.status != 204:
            alerts_refused = self._write("G-DEPENDABOT-ALERTS", Action("set", "Dependabot alerts"), "PUT",
                                         "vulnerability-alerts")
        if enabled("dependabot_security_updates"):
            return
        if alerts_refused:     # security updates depend on the alerts, so do not attempt them
            self._refuse("G-DEPENDABOT-UPDATES", "set Dependabot security updates was not attempted, because "
                                                 "it needs Dependabot alerts and enabling them was refused")
        else:
            self._write("G-DEPENDABOT-UPDATES", Action("set", "Dependabot security updates"), "PUT",
                        "automated-security-fixes")

    def sync_vulnerability_reporting(self) -> None:
        if self.repo.private:
            self.out.unavailable["G-VULN-REPORTING"] = VULN_REPORTING_PRIVATE
            return
        read = self._read("read private vulnerability reporting", "private-vulnerability-reporting")
        if read is None or not (read.data or {}).get("enabled"):
            self._write("G-VULN-REPORTING", Action("set", "private vulnerability reporting"), "PUT",
                        "private-vulnerability-reporting")

    def probe_code_scanning(self) -> None:
        """On a private repository, record code scanning as not available when GitHub says so; any other answer
        that is not 2xx goes to the owner, who can find out."""
        if not self.repo.private:
            return
        r = self.gh.request("GET", "code-scanning/alerts?per_page=1")
        if r.ok:
            return
        if r.status == 403 and "must be enabled" in r.message.lower():
            self.out.unavailable["F-CODEQL"] = r.message
        else:
            self._refuse("F-CODEQL", CODE_SCANNING_UNREAD.format(answer=_describe(r)))


def reconcile_settings(gh: GitHub, m: Manifest, repo: RepoIdentity, paths: Paths, *, dry_run: bool) -> Outcome:
    """The ruleset, merge settings and security features; each is read first and written only when different.

    The resolved ruleset is always written to `paths.ruleset_out`, so the owner can import it. A refused
    write adds a Refusal and the next step runs. With `dry_run`, only GET requests are made.
    """
    template = json.loads((paths.templates / "protect-main.json").read_text(encoding="utf-8"))
    desired = ruleset(m.project.required_approvals, template)
    paths.ruleset_out.parent.mkdir(parents=True, exist_ok=True)
    paths.ruleset_out.write_text(json.dumps(desired, indent=2) + "\n", encoding="utf-8")
    side = _SettingsSide(gh, repo, dry_run)
    side.sync_ruleset(desired)
    side.sync_repository_settings()
    side.sync_vulnerability_reporting()
    side.probe_code_scanning()
    return side.out


def find_adr(paths: Paths) -> str | None:
    """`docs/adr/0001-<slug>.md` when exactly one file matches, else None."""
    found = [f for f in (paths.root / "docs/adr").glob("0001-?*.md") if f.is_file()]
    return f"docs/adr/{found[0].name}" if len(found) == 1 else None


def reconcile(gh: GitHub, m: Manifest, repo: RepoIdentity, paths: Paths, *, dry_run: bool) -> Outcome:
    """The issues side, then the settings side, with their outcomes merged.

    The lock is loaded from and saved to the session state as it changes. Unless this is a dry run, the
    features found not available are merged into unavailable.json, after dropping what was stored for
    the SETTINGS_ITEMS this completed run has settled afresh: every one but those a refusal left
    unsettled, whose stored entry, such as GitHub's answer to the owner kept by `record unavailable`,
    stays. An error raised on either side leaves unavailable.json as it was. Without an ADR (possible
    only in a plan), the epic bodies point at the ADR_PLACEHOLDER path.
    """
    issues = reconcile_issues(gh, m, load_lock(paths), find_adr(paths) or ADR_PLACEHOLDER, dry_run=dry_run,
                              save=lambda lock: save_lock(paths, lock))
    settings = reconcile_settings(gh, m, repo, paths, dry_run=dry_run)
    out = Outcome(issues.actions + settings.actions, issues.refusals + settings.refusals,
                  {**issues.unavailable, **settings.unavailable}, issues.orphans + settings.orphans)
    if not dry_run:
        unsettled = {id for r in settings.refusals for id in _UNSETTLED_BY.get(r.item, (r.item,))}
        kept = {k: v for k, v in load_unavailable(paths).items() if k not in SETTINGS_ITEMS or k in unsettled}
        save_unavailable(paths, {**kept, **out.unavailable})
    return out
