"""An in-memory GitHub that answers the `gh api` calls the tool makes."""

import copy
import json
import re
from http import HTTPStatus
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from firstsession.github import GhError

PULL_HEAD_SHA = "0123456789abcdef0123456789abcdef01234567"
_SHA = re.compile(r"[0-9a-f]{40}")
NOT_FOUND = (404, {"message": "Not Found"})
INVALID = (422, {"message": "Validation Failed"})
NOT_AN_OBJECT = (400, {"message": "fake GitHub: the request body is not a JSON object"})
REFUSED = "Resource not accessible by integration"
NO_SECRET_SCANNING = "Secret scanning is not available for this repository."
NO_CODE_SCANNING = "Code Security must be enabled for this repository to use code scanning."
# How the fake declines a ruleset on a private repository without a paid plan. A model, not GitHub's recorded text: the
# tool looks only for "upgrade" or "public" in it, and the live text is on the dev README's list of what is unverified.
RULESETS_NEED_A_PLAN = "Upgrade to GitHub Pro or make this repository public to enable this feature."
MERGE_FIELDS = ("allow_squash_merge", "allow_merge_commit", "allow_rebase_merge",
                "delete_branch_on_merge", "squash_merge_commit_title", "squash_merge_commit_message")
SECURITY_FIELDS = ("secret_scanning", "secret_scanning_push_protection", "dependabot_security_updates")
INT_KEYED = ("issues", "milestones", "sub_issues", "rulesets", "pulls")


class FailAfter(dict):
    """(METHOD, path prefix) -> limit. Assigning or removing a key restarts its success count."""

    def __init__(self, *args, **kwargs):
        super().__init__()
        self.succeeded: dict[tuple[str, str], int] = {}
        self.update(*args, **kwargs)

    def __setitem__(self, key, limit):
        super().__setitem__(key, limit)
        self.succeeded[key] = 0

    def __delitem__(self, key):
        super().__delitem__(key)
        self.succeeded.pop(key, None)

    def pop(self, key, *default):
        self.succeeded.pop(key, None)
        return super().pop(key, *default)

    def popitem(self):
        key, limit = super().popitem()
        self.succeeded.pop(key, None)
        return key, limit

    def clear(self):
        super().clear()
        self.succeeded.clear()

    def update(self, *args, **kwargs):
        for key, limit in dict(*args, **kwargs).items():
            self[key] = limit

    def setdefault(self, key, limit=None):
        if key not in self:
            self[key] = limit
        return self[key]

    def __ior__(self, other):
        self.update(other)
        return self


class FakeGitHub:
    def __init__(self, owner="octo", repo="demo", *, private=False, is_template=False,
                 admin=True, paid_security=False, paid_plan=False, default_branch="main", has_issues=True):
        self.owner = owner
        self.repo = repo
        self.private = private
        self.admin = admin
        self.paid_security = paid_security      # secret scanning and code scanning on a private repository
        self.paid_plan = paid_plan              # rulesets on a private repository
        self.refuse: set[tuple[str, str]] = set()
        self.fail_after = FailAfter()
        self.calls: list[tuple[str, str, dict | None]] = []
        self.issues: dict[int, dict] = {}
        self.labels: dict[str, dict] = {}
        self.milestones: dict[int, dict] = {}
        self.sub_issues: dict[int, list[int]] = {}
        self.rulesets: dict[int, dict] = {}
        self.pulls: dict[int, dict] = {}
        self.refs: dict[str, str] = {}            # "refs/heads/<branch>" -> sha, only those made through the API
        self.vulnerability_alerts = False
        self.private_vulnerability_reporting = False
        self.repo_settings: dict = {
            "is_template": is_template,
            "default_branch": default_branch,
            "has_issues": has_issues,
            "allow_squash_merge": True,
            "allow_merge_commit": True,
            "allow_rebase_merge": True,
            "delete_branch_on_merge": False,
            "squash_merge_commit_title": "COMMIT_OR_PR_TITLE",
            "squash_merge_commit_message": "COMMIT_MESSAGES",
            "security_and_analysis": {name: {"status": "disabled"} for name in SECURITY_FIELDS},
        }

    @property
    def fail_after(self) -> FailAfter:
        return self._fail_after

    @fail_after.setter
    def fail_after(self, value: dict) -> None:
        self._fail_after = FailAfter(value)

    # -- state helpers -------------------------------------------------------

    def add_pull(self, number: int, title: str, head_ref: str, state: str = "open",
                 milestone: int | None = None, *, base_ref: str = "main", body: str | None = None) -> None:
        self.pulls[number] = {
            "number": number,
            "title": title,
            "body": body,
            "state": state,
            "head": {"ref": head_ref, "sha": PULL_HEAD_SHA},
            "base": {"ref": base_ref},
            "milestone": self._milestone_ref(milestone),
        }

    def _milestone_ref(self, number: int | None) -> dict | None:
        if number is None:
            return None
        return {"number": number, "title": self.milestones[number]["title"]}

    def _label_refs(self, names: list[str]) -> list[dict]:
        return [copy.deepcopy(self.labels.get(name, {"name": name})) for name in names]

    def _pull_as_issue(self, pull: dict) -> dict:
        n = pull["number"]
        return {"number": n, "id": 1000 + n, "title": pull["title"], "body": pull.get("body"),
                "state": pull["state"], "labels": [], "milestone": pull["milestone"],
                "pull_request": {"url": f"https://api.github.com/repos/{self.owner}/{self.repo}/pulls/{n}"}}

    def _issue_or_pull(self, n: int) -> dict | None:
        if n in self.issues:
            return self.issues[n]
        if n in self.pulls:
            return self._pull_as_issue(self.pulls[n])
        return None

    def _apply_issue_fields(self, issue: dict, body: dict) -> tuple[int, Any] | None:
        for key in ("title", "body", "state"):
            if key in body:
                issue[key] = body[key]
        if "labels" in body:
            issue["labels"] = self._label_refs(body["labels"])
        if "milestone" in body:
            if body["milestone"] is not None and body["milestone"] not in self.milestones:
                return INVALID
            issue["milestone"] = self._milestone_ref(body["milestone"])
        return None

    # -- the request door ----------------------------------------------------

    def handle(self, method: str, path: str, body: dict | None) -> tuple[int, Any]:
        self.calls.append((method, path, copy.deepcopy(body)))
        watched = [key for key in self.fail_after if key[0] == method and path.startswith(key[1])]
        for key in watched:
            if self.fail_after.succeeded[key] >= self.fail_after[key]:
                raise GhError(f"fake network failure on {method} {path}")
        if any(m == method and path.startswith(prefix) for m, prefix in self.refuse):
            return 403, {"message": REFUSED}
        split = urlsplit(path)
        query = {k: v[-1] for k, v in parse_qs(split.query).items()}
        parts = [unquote(p) for p in split.path.split("/")] if split.path else []
        status, data = self._route(method, parts, query, body or {})
        if 200 <= status < 300:
            for key in watched:
                self.fail_after.succeeded[key] += 1
        return status, copy.deepcopy(data)

    def _route(self, method: str, parts: list[str], query: dict, body: dict) -> tuple[int, Any]:
        if parts[:2] == ["git", "refs"]:
            return self._git_ref(method, parts[2:], body)
        route = (method, len(parts), parts[0] if parts else "")
        tail = parts[1:]
        handlers = {
            ("GET", 0, ""): lambda: self._get_repo(),
            ("PATCH", 0, ""): lambda: self._patch_repo(body),
            ("GET", 1, "labels"): lambda: (200, _page(list(self.labels.values()), query)),
            ("POST", 1, "labels"): lambda: self._post_label(body),
            ("PATCH", 2, "labels"): lambda: self._patch_label(tail[0], body),
            ("GET", 1, "milestones"): lambda: self._get_milestones(query),
            ("POST", 1, "milestones"): lambda: self._post_milestone(body),
            ("PATCH", 2, "milestones"): lambda: self._patch_milestone(tail[0], body),
            ("GET", 1, "issues"): lambda: self._get_issues(query),
            ("POST", 1, "issues"): lambda: self._post_issue(body),
            ("GET", 2, "issues"): lambda: self._get_issue(tail[0]),
            ("PATCH", 2, "issues"): lambda: self._patch_issue(tail[0], body),
            ("GET", 3, "issues"): lambda: self._get_sub_issues(tail, query),
            ("POST", 3, "issues"): lambda: self._post_sub_issue(tail, body),
            ("GET", 1, "rulesets"): lambda: (200, [{"id": r["id"], "name": r.get("name")}
                                                  for r in self.rulesets.values()]),
            ("POST", 1, "rulesets"): lambda: self._post_ruleset(body),
            ("GET", 2, "rulesets"): lambda: self._get_ruleset(tail[0]),
            ("PUT", 2, "rulesets"): lambda: self._put_ruleset(tail[0], body),
            ("GET", 1, "vulnerability-alerts"): lambda: (204, None) if self.vulnerability_alerts else NOT_FOUND,
            ("PUT", 1, "vulnerability-alerts"): lambda: self._set("vulnerability_alerts"),
            ("PUT", 1, "automated-security-fixes"): lambda: self._enable_security_fixes(),
            ("GET", 1, "private-vulnerability-reporting"):
                lambda: (200, {"enabled": self.private_vulnerability_reporting}),
            ("PUT", 1, "private-vulnerability-reporting"): lambda: self._set("private_vulnerability_reporting"),
            ("GET", 2, "code-scanning"): lambda: self._get_code_scanning_alerts(tail[0]),
            ("GET", 1, "pulls"): lambda: self._get_pulls(query),
            ("POST", 1, "pulls"): lambda: self._post_pull(body),
            ("GET", 2, "pulls"): lambda: self._get_pull(tail[0]),
            ("PATCH", 2, "pulls"): lambda: self._patch_pull(tail[0], body),
        }
        handler = handlers.get(route)
        return handler() if handler else NOT_FOUND

    # -- repository ----------------------------------------------------------

    def _get_repo(self) -> tuple[int, Any]:
        data = copy.deepcopy(self.repo_settings)
        if not self.admin:
            for key in MERGE_FIELDS + ("security_and_analysis",):
                data[key] = None
        data.update({
            "name": self.repo,
            "full_name": f"{self.owner}/{self.repo}",
            "private": self.private,
            "permissions": {"admin": self.admin, "maintain": self.admin, "push": True,
                            "triage": True, "pull": True},
        })
        return 200, data

    def _patch_repo(self, body: dict) -> tuple[int, Any]:
        security = body.get("security_and_analysis") or {}
        enables_scanning = (security.get("secret_scanning") or {}).get("status") == "enabled"
        if enables_scanning and self.private and not self.paid_security:
            return 422, {"message": NO_SECRET_SCANNING}
        for key, value in body.items():
            if key == "private":
                self.private = value
            elif key == "security_and_analysis":
                self.repo_settings[key].update(copy.deepcopy(value))
            else:
                self.repo_settings[key] = copy.deepcopy(value)
        return self._get_repo()

    def _set(self, flag: str) -> tuple[int, Any]:
        setattr(self, flag, True)
        return 204, None

    def _enable_security_fixes(self) -> tuple[int, Any]:
        self.repo_settings["security_and_analysis"]["dependabot_security_updates"] = {"status": "enabled"}
        return 204, None

    def _get_code_scanning_alerts(self, name: str) -> tuple[int, Any]:
        if name != "alerts":
            return NOT_FOUND
        if self.private and not self.paid_security:
            return 403, {"message": NO_CODE_SCANNING}
        return 200, []

    # -- labels and milestones -----------------------------------------------

    def _post_label(self, body: dict) -> tuple[int, Any]:
        name = body.get("name")
        if not name or name in self.labels:
            return INVALID
        self.labels[name] = {"name": name, "description": body.get("description", ""),
                             "color": body.get("color", "ededed")}
        return 201, self.labels[name]

    def _patch_label(self, name: str, body: dict) -> tuple[int, Any]:
        if name not in self.labels:
            return NOT_FOUND
        label = self.labels.pop(name)
        label.update({k: body[k] for k in ("description", "color") if k in body})
        label["name"] = body.get("new_name", name)
        self.labels[label["name"]] = label
        return 200, label

    def _get_milestones(self, query: dict) -> tuple[int, Any]:
        state = query.get("state", "open")
        found = [m for _, m in sorted(self.milestones.items()) if state == "all" or m["state"] == state]
        return 200, _page(found, query)

    def _post_milestone(self, body: dict) -> tuple[int, Any]:
        title = body.get("title")
        if not title or any(m["title"] == title for m in self.milestones.values()):
            return INVALID
        number = max(self.milestones, default=0) + 1
        self.milestones[number] = {"number": number, "title": title,
                                   "description": body.get("description"),
                                   "state": body.get("state", "open")}
        return 201, self.milestones[number]

    def _patch_milestone(self, n: str, body: dict) -> tuple[int, Any]:
        milestone = self.milestones.get(_int(n))
        if milestone is None:
            return NOT_FOUND
        milestone.update({k: body[k] for k in ("title", "description", "state") if k in body})
        return 200, milestone

    # -- issues --------------------------------------------------------------

    def _get_issues(self, query: dict) -> tuple[int, Any]:
        state = query.get("state", "open")
        wanted = query.get("milestone")
        found = []
        for n in sorted(set(self.issues) | set(self.pulls)):
            issue = self._issue_or_pull(n)
            if state != "all" and issue["state"] != state:
                continue
            number = issue["milestone"]["number"] if issue["milestone"] else None
            if wanted == "none" and number is not None:
                continue
            if wanted == "*" and number is None:
                continue
            if wanted not in (None, "none", "*") and str(number) != wanted:
                continue
            found.append(issue)
        return 200, _page(found, query)

    def _post_issue(self, body: dict) -> tuple[int, Any]:
        if not body.get("title"):
            return INVALID
        number = max(set(self.issues) | set(self.pulls), default=0) + 1
        issue = {"number": number, "id": 1000 + number, "title": body["title"],
                 "body": body.get("body"), "state": "open", "labels": [], "milestone": None}
        error = self._apply_issue_fields(issue, {k: v for k, v in body.items() if k != "state"})
        if error:
            return error
        self.issues[number] = issue
        return 201, issue

    def _get_issue(self, n: str) -> tuple[int, Any]:
        issue = self._issue_or_pull(_int(n))
        return (200, issue) if issue else NOT_FOUND

    def _patch_issue(self, n: str, body: dict) -> tuple[int, Any]:
        issue = self.issues.get(_int(n))
        if issue is None:
            return NOT_FOUND
        updated = copy.deepcopy(issue)
        error = self._apply_issue_fields(updated, body)
        if error:
            return error
        self.issues[issue["number"]] = updated
        return 200, updated

    def _get_sub_issues(self, tail: list[str], query: dict) -> tuple[int, Any]:
        parent = _int(tail[0])
        if tail[1] != "sub_issues" or parent not in self.issues:
            return NOT_FOUND
        return 200, _page([self.issues[n] for n in self.sub_issues.get(parent, [])], query)

    def _post_sub_issue(self, tail: list[str], body: dict) -> tuple[int, Any]:
        """Link an issue under the parent. An issue that has another parent moves only with `replace_parent: true`."""
        parent = _int(tail[0])
        if tail[1] != "sub_issues" or parent not in self.issues:
            return NOT_FOUND
        child = next((n for n, i in self.issues.items() if i["id"] == body.get("sub_issue_id")), None)
        current = next((p for p, subs in self.sub_issues.items() if child in subs), None)
        if child is None or child == parent or current == parent:
            return INVALID
        if current is not None:
            if body.get("replace_parent") is not True:
                return INVALID
            self.sub_issues[current].remove(child)
        self.sub_issues.setdefault(parent, []).append(child)
        return 201, self.issues[parent]

    # -- rulesets and pulls --------------------------------------------------

    def _post_ruleset(self, body: dict) -> tuple[int, Any]:
        if self.private and not self.paid_plan:
            return 403, {"message": RULESETS_NEED_A_PLAN}
        ruleset_id = max(self.rulesets, default=0) + 1
        self.rulesets[ruleset_id] = {**copy.deepcopy(body), "id": ruleset_id}
        return 201, self.rulesets[ruleset_id]

    def _get_ruleset(self, ruleset_id: str) -> tuple[int, Any]:
        ruleset = self.rulesets.get(_int(ruleset_id))
        return (200, ruleset) if ruleset else NOT_FOUND

    def _put_ruleset(self, ruleset_id: str, body: dict) -> tuple[int, Any]:
        key = _int(ruleset_id)
        if key not in self.rulesets:
            return NOT_FOUND
        if self.private and not self.paid_plan:
            return 403, {"message": RULESETS_NEED_A_PLAN}
        self.rulesets[key] ={**self.rulesets[key], **copy.deepcopy(body), "id": key}
        return 200, self.rulesets[key]

    def _get_pull(self, n: str) -> tuple[int, Any]:
        pull = self.pulls.get(_int(n))
        return (200, pull) if pull else NOT_FOUND

    def _get_pulls(self, query: dict) -> tuple[int, Any]:
        """Filtered by `state` (default open) and by `head`, as `owner:branch` or a bare branch."""
        state = query.get("state", "open")
        owner, _, ref = query.get("head", "").rpartition(":")
        found = [p for _, p in sorted(self.pulls.items()) if (state == "all" or p["state"] == state)
                 and (not ref or (p["head"]["ref"] == ref and owner in ("", self.owner)))]
        return 200, _page(found, query)

    def _post_pull(self, body: dict) -> tuple[int, Any]:
        """An open pull request numbered with the issues. The fake has no branches: the head is not looked up."""
        title, head, base = body.get("title"), body.get("head"), body.get("base")
        if not (title and isinstance(head, str) and head and base):
            return INVALID
        ref = head.removeprefix(f"{self.owner}:")
        if any(p["state"] == "open" and p["head"]["ref"] == ref for p in self.pulls.values()):
            return INVALID
        number = max(set(self.issues) | set(self.pulls), default=0) + 1
        self.add_pull(number, title, ref, base_ref=base, body=body.get("body"))
        return 201, self.pulls[number]

    def _patch_pull(self, n: str, body: dict) -> tuple[int, Any]:
        pull = self.pulls.get(_int(n))
        if pull is None:
            return NOT_FOUND
        if body.get("state", "open") not in ("open", "closed"):
            return INVALID
        pull.update({key: body[key] for key in ("title", "body", "state") if key in body})
        return 200, pull

    # -- branches ------------------------------------------------------------

    def _git_ref(self, method: str, name: list[str], body: dict) -> tuple[int, Any]:
        """POST git/refs creates a ref; PATCH git/refs/<name> moves one made that way. The fake has no commits, so
        a sha is checked for its form only and a move is never refused as not a fast-forward."""
        if method == "POST" and not name:
            ref, status = body.get("ref"), 201
            valid = isinstance(ref, str) and ref.startswith("refs/") and ref.count("/") >= 2 and ref not in self.refs
        elif method == "PATCH" and name:
            ref, status = "/".join(["refs", *name]), 200
            valid = ref in self.refs
        else:
            return NOT_FOUND
        sha = body.get("sha")
        if not (valid and isinstance(sha, str) and _SHA.fullmatch(sha)):
            return INVALID
        self.refs[ref] = sha
        return status, {"ref": ref, "object": {"type": "commit", "sha": sha}}

    # -- the gh command line -------------------------------------------------

    def runner(self, argv: list[str], stdin: str | None) -> tuple[int, str, str]:
        if argv[:4] != ["gh", "api", "--include", "--method"] or len(argv) not in (6, 8):
            return 1, "", f"fake gh: unsupported call {argv}"
        if len(argv) == 8 and argv[6:] != ["--input", "-"]:
            return 1, "", f"fake gh: unsupported call {argv}"
        method, target = argv[4], argv[5]
        body = None
        if len(argv) == 8:
            try:
                body = json.loads(stdin or "")
            except json.JSONDecodeError:
                pass
        base = f"repos/{self.owner}/{self.repo}"
        if len(argv) == 8 and not isinstance(body, dict):
            status, data = NOT_AN_OBJECT
        elif target == base:
            status, data = self.handle(method, "", body)
        elif target.startswith(base + "/"):
            status, data = self.handle(method, target[len(base) + 1:], body)
        else:
            status, data = NOT_FOUND
        reason = HTTPStatus(status).phrase
        text = "" if data is None else json.dumps(data)
        out = f"HTTP/1.1 {status} {reason}\nContent-Type: application/json; charset=utf-8\n\n{text}"
        if 200 <= status < 300:
            return 0, out, ""
        message = data.get("message", reason) if isinstance(data, dict) else reason
        return 1, out, f"gh: {message} (HTTP {status})"

    # -- persistence ---------------------------------------------------------

    def dump(self) -> dict:
        data = {
            "owner": self.owner, "repo": self.repo, "private": self.private, "admin": self.admin,
            "paid_security": self.paid_security, "paid_plan": self.paid_plan,
            "refuse": sorted(list(r) for r in self.refuse),
            "fail_after": [[m, p, n, self.fail_after.succeeded[(m, p)]]
                           for (m, p), n in self.fail_after.items()],
            "calls": [list(c) for c in self.calls],
            "labels": self.labels, "refs": self.refs, "repo_settings": self.repo_settings,
            "vulnerability_alerts": self.vulnerability_alerts,
            "private_vulnerability_reporting": self.private_vulnerability_reporting,
        }
        for name in INT_KEYED:
            data[name] = {str(k): v for k, v in getattr(self, name).items()}
        return copy.deepcopy(data)

    @classmethod
    def load(cls, data: dict) -> "FakeGitHub":
        data = copy.deepcopy(data)
        fake = cls(data["owner"], data["repo"], private=data["private"], admin=data["admin"],
                   paid_security=data["paid_security"], paid_plan=data["paid_plan"])
        fake.refuse = {tuple(r) for r in data["refuse"]}
        for m, p, limit, succeeded in data["fail_after"]:
            fake.fail_after[(m, p)] = limit
            fake.fail_after.succeeded[(m, p)] = succeeded
        fake.calls = [tuple(c) for c in data["calls"]]
        fake.labels = data["labels"]
        fake.refs = data["refs"]
        fake.repo_settings = data["repo_settings"]
        fake.vulnerability_alerts = data["vulnerability_alerts"]
        fake.private_vulnerability_reporting = data["private_vulnerability_reporting"]
        for name in INT_KEYED:
            setattr(fake, name, {int(k): v for k, v in data[name].items()})
        return fake


def _int(text: str) -> int | None:
    return int(text) if text.isdigit() else None


def _page(items: list, query: dict) -> list:
    per_page = int(query.get("per_page", 30))
    page = int(query.get("page", 1))
    return items[(page - 1) * per_page:page * per_page]
