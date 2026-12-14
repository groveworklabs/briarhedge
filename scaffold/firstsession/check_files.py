"""The readiness check of the file deliverables: one Result per F- item of DELIVERABLES.

An item whose file holds a marker fails with "has unwritten sections", whatever else holds. Items that need the
roadmap manifest fail with NO_MANIFEST while there is no valid one. Status and Result are defined here.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from enum import Enum
from functools import cached_property

from firstsession.deliverables import DELIVERABLES
from firstsession.manifest import Manifest
from firstsession.markers import find_markers, fixed_chunks, strip_banner
from firstsession.paths import Paths
from firstsession.render import DERIVED, INSTALL_ONCE, fill
from firstsession.render import roadmap as rendered_roadmap
from firstsession.sections import REQUIRED, missing_sections
from firstsession.state import Lock, RepoIdentity


class Status(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_AVAILABLE = "NOT AVAILABLE"
    UNVERIFIED = "UNVERIFIED"
    CONFIRMED = "CONFIRMED BY OWNER"


@dataclass(frozen=True)
class Result:
    id: str
    status: Status
    detail: str


_UNWRITTEN = "has unwritten sections"
NO_MANIFEST = "the roadmap manifest is missing or invalid; run scaffold/first-session plan to see why"
_RENDER = "run: scaffold/first-session render"
_HYGIENE = (".editorconfig", ".gitattributes", ".gitignore")
_WORKFLOWS = ("pr-conventions.yml", "secret-scan.yml", "codeql.yml", "first-session.yml")
_AGENT_POINTERS = ("docs/PRODUCT.md", "docs/ROADMAP.md", "docs/adr/", "CONTRIBUTING.md", "SECURITY.md")
_ADR_HEADER = ("Status", "Date", "Decision")
_LINK = re.compile(r"https?://")
_HEADING_LINE = re.compile(r" {0,3}#{1,6}(?:[ \t]|$)")

_FILES = {   # the files each item reads, passed to its check; F-ADR's are found by glob
    "F-README": ("README.md",), "F-LICENSE": ("LICENSE",), "F-PRODUCT": ("docs/PRODUCT.md",),
    "F-ROADMAP": ("docs/ROADMAP.md",), "F-AGENTS": ("AGENTS.md",), "F-CLAUDE": ("CLAUDE.md",),
    "F-COPILOT": (".github/copilot-instructions.md",), "F-CONTRIBUTING": ("CONTRIBUTING.md",),
    "F-SECURITY": ("SECURITY.md",), "F-CODEOWNERS": (".github/CODEOWNERS",),
    "F-ISSUE-TEMPLATES": (".github/ISSUE_TEMPLATE/config.yml", ".github/ISSUE_TEMPLATE/bug_report.yml",
                          ".github/ISSUE_TEMPLATE/feature_request.yml"),
    "F-PR-TEMPLATE": (".github/PULL_REQUEST_TEMPLATE.md",),
    "F-PR-CONVENTIONS": (".github/workflows/pr-conventions.yml",),
    "F-SECRET-SCAN": (".github/workflows/secret-scan.yml",),
    "F-CODEQL": (".github/workflows/codeql.yml",), "F-DEPENDABOT": (".github/dependabot.yml",),
    "F-HYGIENE": _HYGIENE, "F-MARKERS": (), "F-PATHS": ()}

_Verdict = tuple[Status, str]


def check_files(paths: Paths, m: Manifest | None, repo: RepoIdentity, lock: Lock,
                unavailable: dict[str, str], tracked: list[str]) -> list[Result]:
    """One Result per F- item, in registry order. `tracked` lists the repository's tracked paths."""
    c = _Checker(paths, m, repo, lock, unavailable, tracked)
    checks = {"F-README": c.readme, "F-LICENSE": c.license, "F-PRODUCT": c.product, "F-ADR": c.adr,
              "F-ROADMAP": c.roadmap, "F-AGENTS": c.agents, "F-CLAUDE": c.claude, "F-COPILOT": c.copilot,
              "F-CONTRIBUTING": c.fixed_text, "F-SECURITY": c.fixed_text, "F-CODEOWNERS": c.rendered,
              "F-ISSUE-TEMPLATES": c.issue_templates, "F-PR-TEMPLATE": c.fixed_text,
              "F-PR-CONVENTIONS": c.shipped, "F-SECRET-SCAN": c.shipped, "F-CODEQL": c.codeql,
              "F-DEPENDABOT": c.shipped, "F-HYGIENE": c.hygiene, "F-MARKERS": c.markers,
              "F-PATHS": c.allowed_paths}
    results = []
    for d in DELIVERABLES:
        if d.group != "files":
            continue
        files = c.adr_files() if d.id == "F-ADR" else _FILES[d.id]
        if any(find_markers(text) for text in map(c.text, files) if text is not None):
            results.append(Result(d.id, Status.FAIL, _UNWRITTEN))
        else:
            results.append(Result(d.id, *checks[d.id](*files)))
    return results


def _verdict(problems: list[str]) -> _Verdict:
    return (Status.FAIL, "; ".join(problems)) if problems else (Status.PASS, "")


def _has_text(gap: str) -> bool:
    """True if `gap` has a non-blank line that is not a heading."""
    return any(line.strip() and not _HEADING_LINE.match(line) for line in gap.splitlines())


def _place(before: str) -> str:
    """Where a gap is: under the last heading of the fixed text before it."""
    lines = before.splitlines()
    heading = next((line.strip() for line in reversed(lines) if _HEADING_LINE.match(line)), None)
    if heading:
        return f'under "{heading}"'
    return f'after "{lines[-1].strip()}"' if lines else "at the top"


def _allowed(path: str) -> bool:
    if "/" not in path:
        return path.endswith(".md") or path == "LICENSE" or path.startswith("LICENSE.") or path in _HYGIENE
    if path.startswith(".github/workflows/"):
        return path.removeprefix(".github/workflows/") in _WORKFLOWS
    return path.startswith(("docs/", "scaffold/", ".github/"))


class _Checker:
    """The checks, one method per item, each returning (status, detail). Paths are relative to the root."""

    def __init__(self, paths: Paths, m: Manifest | None, repo: RepoIdentity, lock: Lock,
                 unavailable: dict[str, str], tracked: list[str]):
        self.p, self.m, self.repo, self.lock = paths, m, repo, lock
        self.unavailable, self.tracked = unavailable, tracked

    # -- reading -------------------------------------------------------------

    def text(self, rel: str) -> str | None:
        """The file's text with line endings normalised to \\n, or None if there is no such file."""
        path = self.p.root / rel
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None

    def adr_files(self) -> tuple[str, ...]:
        return tuple(sorted(f"docs/adr/{f.name}" for f in (self.p.root / "docs/adr").glob("0001-*.md") if f.is_file()))

    @cached_property
    def hashes(self) -> dict[str, str]:
        """Path -> sha256 of every shipped file, from shipped.sha256."""
        pairs = (line.split(maxsplit=1) for line in self.p.shipped.read_text(encoding="utf-8").splitlines() if line)
        return {path: digest for digest, path in pairs}

    # -- shared rules --------------------------------------------------------

    def missing(self, rel: str, text: str | None, document: str) -> list[str]:
        if text is None:
            return [f"{rel} is missing"]
        absent = missing_sections(text, REQUIRED[document])
        return [f"no section: {', '.join(absent)}"] if absent else []

    def not_rendered(self, rel: str) -> list[str]:
        expected = fill((self.p.templates / DERIVED[rel]).read_text(encoding="utf-8"), self.m, self.repo)
        text = self.text(rel)
        if text is None:
            return [f"{rel} is missing"]
        return [] if text == expected else [f"{rel} is not what the tool renders; {_RENDER}"]

    def not_shipped(self, rel: str) -> list[str]:
        path = self.p.root / rel
        if not path.is_file():
            return [f"{rel} is missing"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != self.hashes[rel]:
            return [f"{rel} differs from the shipped file"]
        return []

    # -- the items -----------------------------------------------------------

    def readme(self, rel: str) -> _Verdict:
        return _verdict(self.missing(rel, self.text(rel), "readme"))

    def license(self, rel: str) -> _Verdict:
        text = self.text(rel)
        if (text is not None and text.strip()) or (self.m is not None and self.m.project.license == "proprietary"):
            return _verdict([])
        return _verdict([f"{rel} is missing or empty"])

    def product(self, rel: str) -> _Verdict:
        return _verdict(self.missing(rel, self.text(rel), "product"))

    def adr(self, *rels: str) -> _Verdict:
        if len(rels) != 1:
            return _verdict([f"expected exactly one docs/adr/0001-*.md, found {len(rels)}"])
        text = self.text(rels[0])
        lines = text.splitlines()
        problems = [f'no "{word}:" line in the first 20 lines' for word in _ADR_HEADER
                    if not any(re.search(rf"\b{word}\b.*:", line) for line in lines[:20])]
        problems += self.missing(rels[0], text, "adr")
        rows = sum(1 for line in lines if line.lstrip().startswith("|") and _LINK.search(line))
        if rows < 3:
            problems.append(f"{rows} table rows link to a source; at least 3 are needed")
        return _verdict(problems)

    def roadmap(self, rel: str) -> _Verdict:
        if self.m is None:
            return _verdict([NO_MANIFEST])
        keys = [key for phase in self.m.phases for key in (phase.version, *(i.key for i in phase.issues))]
        absent = (["milestone"] if self.lock.milestone is None else []) + [k for k in keys if k not in self.lock.issues]
        problems = [f"not created yet: {', '.join(absent)}"] if absent else []
        text = self.text(rel)
        if text is None:
            problems.append(f"{rel} is missing")
        elif text != rendered_roadmap(self.m, self.repo, self.lock):
            problems.append(f"{rel} is not what the tool renders; {_RENDER}")
        return _verdict(problems)

    def agents(self, rel: str) -> _Verdict:
        text = self.text(rel)
        if text is None:
            return _verdict([f"{rel} is missing"])
        body = strip_banner(text)
        problems = self.missing(rel, body, "agents")
        absent = [pointer for pointer in _AGENT_POINTERS if pointer not in body]
        if absent:
            problems.append(f"does not mention: {', '.join(absent)}")
        return _verdict(problems)

    def claude(self, rel: str) -> _Verdict:
        text = self.text(rel)
        if text is None:
            return _verdict([f"{rel} is missing"])
        return _verdict([] if "@AGENTS.md" in text.splitlines() else ["no line that is exactly @AGENTS.md"])

    def copilot(self, rel: str) -> _Verdict:
        text = self.text(rel)
        if text is None:
            return _verdict([f"{rel} is missing"])
        problems = [] if "AGENTS.md" in text else ["does not mention AGENTS.md"]
        if sum(1 for line in text.splitlines() if line.strip()) < 3:
            problems.append("fewer than three non-blank lines")
        return _verdict(problems)

    def fixed_text(self, rel: str) -> _Verdict:
        """The template's fixed chunks appear in its order, and each place it has a write line holds written text."""
        if self.m is None:
            return _verdict([NO_MANIFEST])
        text = self.text(rel)
        if text is None:
            return _verdict([f"{rel} is missing"])
        template = fill((self.p.templates / INSTALL_ONCE[rel]).read_text(encoding="utf-8"), self.m, self.repo)
        chunks = fixed_chunks(template)
        spans: list[tuple[int, int]] = []           # where each chunk is in the file
        for chunk in chunks:
            start = text.find(chunk, spans[-1][1] if spans else 0)
            if start < 0:
                lines = chunk.splitlines()
                line = next((line for line in lines if line.strip() and line not in text), lines[0])
                return _verdict([f'the template\'s fixed text was changed or moved at "{line}"'])
            spans.append((start, start + len(chunk)))
        # (start, end, the fixed text before it) of each place where the template has a write line
        gaps = [(spans[k - 1][1], spans[k][0], "\n".join(chunks[:k])) for k in range(1, len(chunks))]
        if not chunks or not template.lstrip().startswith(chunks[0]):
            gaps.insert(0, (0, spans[0][0] if spans else len(text), ""))
        if chunks and not template.rstrip().endswith(chunks[-1]):
            gaps.append((spans[-1][1], len(text), "\n".join(chunks)))
        return _verdict([f"{rel}: nothing written {_place(before)}"
                         for start, end, before in gaps if not _has_text(text[start:end])])

    def rendered(self, rel: str) -> _Verdict:
        return _verdict([NO_MANIFEST] if self.m is None else self.not_rendered(rel))

    def issue_templates(self, config: str, bug_report: str, feature_request: str) -> _Verdict:
        if self.m is None:
            return _verdict([NO_MANIFEST])
        return _verdict(self.not_rendered(config) + self.not_rendered(bug_report) + self.not_shipped(feature_request))

    def shipped(self, rel: str) -> _Verdict:
        return _verdict(self.not_shipped(rel))

    def codeql(self, rel: str) -> _Verdict:
        if "F-CODEQL" not in self.unavailable:
            return _verdict(self.not_shipped(rel))
        if (self.p.root / rel).exists():
            return _verdict(["remove it, code scanning cannot run here"])
        return Status.NOT_AVAILABLE, self.unavailable["F-CODEQL"]

    def hygiene(self, *rels: str) -> _Verdict:
        absent = [rel for rel in rels if not (self.p.root / rel).is_file()]
        return _verdict([f"missing: {', '.join(absent)}"] if absent else [])

    def markers(self) -> _Verdict:
        found = []
        for rel in self.tracked:
            text = None if rel.startswith("scaffold/") else self.text(rel)
            if text is not None:
                found += [f"{rel}:{n}" for n, _ in find_markers(text)]
        return _verdict([f"unwritten sections at {', '.join(found)}"] if found else [])

    def allowed_paths(self) -> _Verdict:
        outside = [path for path in self.tracked if not _allowed(path)]
        return _verdict([f"outside the allowed paths: {', '.join(outside)}"] if outside else [])
