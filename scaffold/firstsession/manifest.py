"""The roadmap manifest: one TOML file that describes a project's roadmap.

`load` parses and validates it, reporting every problem at once.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

SCAFFOLD_GATES = ("layout", "dev_environment", "ci", "dependency_audit", "code_scanning",
                  "generated_code", "workflow_hardening", "required_checks", "agent_docs", "secrets")

_NAME = re.compile(r"^[a-z][a-z0-9-]*$")
_VERSION = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
_TITLE_MAX = 256


class ManifestError(Exception):
    """The manifest is invalid; `problems` lists every problem found."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Project:
    name: str
    tagline: str
    license: str
    required_approvals: int


@dataclass(frozen=True)
class Area:
    name: str
    description: str


@dataclass(frozen=True)
class Issue:
    key: str
    title: str
    areas: tuple[str, ...]
    scope: str
    acceptance: tuple[str, ...]
    gates: dict[str, str] | None


@dataclass(frozen=True)
class Phase:
    version: str
    name: str
    goal: str
    areas: tuple[str, ...]
    exit_criteria: tuple[str, ...]
    issues: tuple[Issue, ...]


@dataclass(frozen=True)
class Manifest:
    project: Project
    milestone_description: str
    areas: tuple[Area, ...]
    phases: tuple[Phase, ...]
    release_checklist: tuple[str, ...]
    horizons: tuple[str, ...]


def load(path: Path) -> Manifest:
    """Load and validate the manifest at `path`; raise ManifestError listing every problem."""
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ManifestError([f"manifest: invalid TOML: {e}"]) from None
    v = _Validator()
    manifest = v.manifest(data)
    if v.problems:
        raise ManifestError(v.problems)
    return manifest


class _Validator:
    def __init__(self) -> None:
        self.problems: list[str] = []

    def problem(self, location: str, text: str) -> None:
        self.problems.append(f"{location}: {text}")

    # -- generic checks -------------------------------------------------

    def table(self, value: object, location: str, keys: tuple[str, ...]) -> dict:
        if not isinstance(value, dict):
            self.problem(location, "must be a table")
            return {}
        for key in value:
            if key not in keys:
                self.problem(f"{location}.{key}" if location else key, "unknown key")
        return value

    def tables(self, value: object, location: str) -> list[dict]:
        if value is None:
            value = []
        if not isinstance(value, list) or not all(isinstance(t, dict) for t in value):
            self.problem(location, "must be an array of tables")
            return []
        return value

    def text(self, table: dict, key: str, location: str) -> str:
        value = table.get(key)
        if not isinstance(value, str) or not value.strip():
            self.problem(f"{location}.{key}", "must be a non-empty string")
            return ""
        return value

    def texts(self, table: dict, key: str, location: str, required: bool = True) -> tuple[str, ...]:
        value = table.get(key, [])
        if not isinstance(value, list):
            self.problem(f"{location}.{key}", "must be a list of strings")
            return ()
        if required and not value:
            self.problem(f"{location}.{key}", "must not be empty")
        for i, item in enumerate(value):
            if not isinstance(item, str) or not item.strip():
                self.problem(f"{location}.{key}[{i}]", "must be a non-empty string")
        return tuple(item for item in value if isinstance(item, str))

    def area_refs(self, table: dict, location: str, defined: set[str]) -> tuple[str, ...]:
        refs = self.texts(table, "areas", location)
        for ref in refs:
            if ref and ref not in defined:
                self.problem(f"{location}.areas", f"unknown area '{ref}'")
        return refs

    # -- sections -------------------------------------------------------

    def manifest(self, data: dict) -> Manifest:
        self.table(data, "", ("project", "milestone", "areas", "phases", "release", "horizons"))
        project = self.project(data.get("project"))
        milestone = self.table(data.get("milestone"), "milestone", ("description",))
        description = self.text(milestone, "description", "milestone")
        areas = self.areas(data.get("areas"))
        phases = self.phases(data.get("phases"), {a.name for a in areas})
        release = self.table(data.get("release"), "release", ("checklist",))
        checklist = self.texts(release, "checklist", "release")
        horizons = self.table(data.get("horizons"), "horizons", ("items",))
        items = self.texts(horizons, "items", "horizons")
        return Manifest(project, description, areas, phases, checklist, items)

    def project(self, value: object) -> Project:
        t = self.table(value, "project", ("name", "tagline", "license", "required_approvals"))
        approvals = t.get("required_approvals", 0)
        if isinstance(approvals, bool) or not isinstance(approvals, int) or not 0 <= approvals <= 10:
            self.problem("project.required_approvals", "must be an integer from 0 to 10")
            approvals = 0
        return Project(self.text(t, "name", "project"), self.text(t, "tagline", "project"),
                       self.text(t, "license", "project"), approvals)

    def areas(self, value: object) -> tuple[Area, ...]:
        tables = self.tables(value, "areas")
        if not tables:
            self.problem("areas", "at least one area is required")
        areas: list[Area] = []
        seen: set[str] = set()
        for i, raw in enumerate(tables):
            location = f"areas[{i}]"
            t = self.table(raw, location, ("name", "description"))
            name = self.text(t, "name", location)
            if name and not _NAME.fullmatch(name):
                self.problem(f"{location}.name", f"'{name}' must match {_NAME.pattern}")
            if name in seen:
                self.problem(f"{location}.name", f"area name '{name}' is not unique")
            seen.add(name)
            areas.append(Area(name, self.text(t, "description", location)))
        if "devops" not in seen:
            self.problem("areas", "an area named 'devops' must exist")
        return tuple(areas)

    def phases(self, value: object, defined: set[str]) -> tuple[Phase, ...]:
        tables = self.tables(value, "phases")
        if len(tables) < 2:
            self.problem("phases", "at least two phases are required")
        phases: list[Phase] = []
        keys: set[str] = set()
        titles: set[str] = set()
        previous: tuple[int, ...] | None = None
        for i, raw in enumerate(tables):
            location = f"phases[{i}]"
            t = self.table(raw, location, ("version", "name", "goal", "areas", "exit_criteria", "issues"))
            version = self.text(t, "version", location)
            match = _VERSION.fullmatch(version)
            if version and not match:
                self.problem(f"{location}.version", f"'{version}' must match vMAJOR.MINOR.PATCH")
            if match:
                current = tuple(int(n) for n in match.groups())
                if previous is not None and current <= previous:
                    self.problem(f"{location}.version", f"'{version}' must be greater than the previous phase's")
                previous = current
            if i == 0 and version != "v0.1.0":
                self.problem(f"{location}.version", "the first phase must be v0.1.0")
            if i == len(tables) - 1 and i > 0 and version != "v1.0.0":
                self.problem(f"{location}.version", "the last phase must be v1.0.0")
            name = self.text(t, "name", location)
            goal = self.text(t, "goal", location)
            areas = self.area_refs(t, location, defined)
            exit_criteria = self.texts(t, "exit_criteria", location)
            issue_tables = self.tables(t.get("issues"), f"{location}.issues")
            if not issue_tables:
                self.problem(f"{location}.issues", "must not be empty")
            issues = tuple(self.issue(raw_issue, f"{location}.issues[{j}]", defined, keys, titles,
                                      is_scaffold=(i == 0 and j == 0))
                           for j, raw_issue in enumerate(issue_tables))
            phases.append(Phase(version, name, goal, areas, exit_criteria, issues))
        return tuple(phases)

    def issue(self, raw: dict, location: str, defined: set[str], keys: set[str], titles: set[str],
              is_scaffold: bool) -> Issue:
        t = self.table(raw, location, ("key", "title", "areas", "scope", "acceptance", "gates"))
        key = self.text(t, "key", location)
        if key and not _NAME.fullmatch(key):
            self.problem(f"{location}.key", f"'{key}' must match {_NAME.pattern}")
        if key in keys:
            self.problem(f"{location}.key", f"issue key '{key}' is not unique")
        keys.add(key)
        title = self.text(t, "title", location)
        if len(title) > _TITLE_MAX:
            self.problem(f"{location}.title", f"must be at most {_TITLE_MAX} characters")
        if title in titles:
            self.problem(f"{location}.title", f"issue title '{title}' is not unique")
        titles.add(title)
        areas = self.area_refs(t, location, defined)
        scope = self.text(t, "scope", location)
        has_gates = "gates" in t
        acceptance = self.texts(t, "acceptance", location, required=not has_gates)
        gates = None
        if is_scaffold:
            if key != "scaffold":
                self.problem(f"{location}.key", "the first issue of the first phase must be 'scaffold'")
            if "devops" not in areas:
                self.problem(f"{location}.areas", "the scaffold issue's areas must include 'devops'")
            gates = self.gates(t.get("gates"), f"{location}.gates")
        elif has_gates:
            self.problem(f"{location}.gates", "only the scaffold issue may have gates")
        return Issue(key, title, areas, scope, acceptance, gates)

    def gates(self, value: object, location: str) -> dict[str, str]:
        if value is None:
            self.problem(location, "the scaffold issue must have gates")
            return {}
        t = self.table(value, location, SCAFFOLD_GATES)
        gates: dict[str, str] = {}
        for gate in SCAFFOLD_GATES:
            if gate not in t:
                self.problem(location, f"missing gate '{gate}'")
            else:
                gates[gate] = self.text(t, gate, location)
        return gates
