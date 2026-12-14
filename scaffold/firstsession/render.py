"""Rendering: `docs/ROADMAP.md` from the manifest and lock, and the project files from `scaffold/templates/`.

DERIVED files are always overwritten. INSTALL_ONCE files are written only when they do not exist yet,
because the agent completes their marked sections in place.
"""

from __future__ import annotations

import json
import re

from firstsession.desired import MILESTONE_TITLE
from firstsession.manifest import Manifest
from firstsession.paths import Paths
from firstsession.state import Lock, RepoIdentity

DERIVED = {                                   # always overwritten
    "docs/ROADMAP.md": None,                  # produced by roadmap()
    ".github/CODEOWNERS": "CODEOWNERS",
    ".github/ISSUE_TEMPLATE/config.yml": "ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml": "ISSUE_TEMPLATE/bug_report.yml"}
INSTALL_ONCE = {                              # written only when the destination does not exist
    "CONTRIBUTING.md": "CONTRIBUTING.md", "SECURITY.md": "SECURITY.md",
    ".github/PULL_REQUEST_TEMPLATE.md": "PULL_REQUEST_TEMPLATE.md"}

_TOKEN = re.compile(r"\{\{(.*?)\}\}")


class TemplateError(Exception):
    """A template holds a token that `fill` does not know."""


def _chart_text(text: str) -> str:
    """Text for a quoted Mermaid label: `#` and `"` become entity codes, which Mermaid shows as the characters."""
    return text.replace("#", "#35;").replace('"', "#quot;")


def roadmap(m: Manifest, repo: RepoIdentity, lock: Lock) -> str:
    """`docs/ROADMAP.md`. Issue and milestone references appear only where the lock has a number."""
    ga, url, phases = MILESTONE_TITLE, repo.html_url, m.phases

    def number(key: str) -> int | None:
        ref = lock.issues.get(key)
        return None if ref is None else ref.number

    def link(n: int) -> str:
        return f"[#{n}]({url}/issues/{n})"

    milestone = f"**`{ga}` GitHub Milestone**"
    if lock.milestone is not None:
        milestone = f"[{milestone}]({url}/milestone/{lock.milestone})"
    out = [f"# `{m.project.name}` — Roadmap to `{ga}`", "",
           f"All work toward General Availability is tracked under the single {milestone}, organized into "
           f"**{len(phases)} vertical phases** (`{phases[0].version}` → `{phases[-1].version}`) "
           "using GitHub Parent Issues (`epic`) and native Sub-Issues.", "",
           "Each phase ships runnable, tested, documented software rather than disconnected horizontal layers.", "",
           "```mermaid", "flowchart LR"]
    nodes = []
    for i, p in enumerate(phases, 1):
        n = number(p.version)
        label = p.version if n is None else f"{p.version} (#{n})"
        nodes.append(f'M{i}["{label}\\n{_chart_text(p.name)}"]')
    out.append(f"    {nodes[0]} --> {nodes[1]}")
    out += [f"    M{i} --> {node}" for i, node in enumerate(nodes[2:], 2)]
    out += ["```", ""]
    for i, p in enumerate(phases, 1):
        n = number(p.version)
        heading = f"## Phase {i} — `{p.version}`: {p.name}"
        if n is not None:
            heading += f" ({link(n)})"
        out += ["---", "", heading, "", f"**Goal:** {p.goal}", "", "### Sub-Issues"]
        for issue in p.issues:
            n = number(issue.key)
            out.append(f"- {issue.title}" if n is None else f"- {link(n)} — {issue.title}")
        out += ["", "### Exit Criteria", *(f"- {c}" for c in p.exit_criteria), ""]
        if i == len(phases):
            out += [f"### `{ga}` GA Release Checklist", *(f"- [ ] {c}" for c in m.release_checklist), ""]
    out += ["---", "", f"## Post-`{ga}` Horizons (Future)", *(f"- {h}" for h in m.horizons)]
    return "\n".join(out) + "\n"


def fill(template_text: str, m: Manifest, repo: RepoIdentity) -> str:
    """Replace `{{owner}}`, `{{repo}}`, `{{name}}` and `{{areas}}`; raise TemplateError on any other token."""
    values = {"owner": repo.owner, "repo": repo.name, "name": m.project.name,
              "areas": "\n".join("        - " + json.dumps(f"{a.name}: {a.description}", ensure_ascii=False)
                                 for a in m.areas)}

    def replace(match: re.Match) -> str:
        if match.group(1) not in values:
            raise TemplateError(f"unknown template token {match.group(0)}")
        return values[match.group(1)]

    return _TOKEN.sub(replace, template_text)


def render_all(m: Manifest, repo: RepoIdentity, lock: Lock, paths: Paths) -> list[str]:
    """Write every DERIVED file and each missing INSTALL_ONCE file; return the destinations written, in order."""
    pending: list[tuple[str, str]] = []
    for dest, template in [*DERIVED.items(), *INSTALL_ONCE.items()]:
        if dest in INSTALL_ONCE and (paths.root / dest).exists():
            continue
        if template is None:
            text = roadmap(m, repo, lock)
        else:
            text = fill((paths.templates / template).read_text(encoding="utf-8"), m, repo)
        pending.append((dest, text))
    for dest, text in pending:
        target = paths.root / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return [dest for dest, _ in pending]
