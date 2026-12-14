"""The deliverables of the first session, in report order. scaffold/DELIVERABLES.md lists the same IDs."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Deliverable:
    id: str
    title: str
    group: str  # "process" | "files" | "github"


DELIVERABLES: tuple[Deliverable, ...] = (
    Deliverable("P-GATE-1", "Direction approved by the owner (Gate 1)", "process"),
    Deliverable("P-GATE-2", "Roadmap approved by the owner (Gate 2)", "process"),
    Deliverable("F-README", "Product README", "files"),
    Deliverable("F-LICENSE", "License", "files"),
    Deliverable("F-PRODUCT", "Product specification", "files"),
    Deliverable("F-ADR", "Stack decision (ADR-0001)", "files"),
    Deliverable("F-ROADMAP", "Roadmap to v1.0.0", "files"),
    Deliverable("F-AGENTS", "Agent guide", "files"),
    Deliverable("F-CLAUDE", "Claude Code entry point", "files"),
    Deliverable("F-COPILOT", "Copilot entry point", "files"),
    Deliverable("F-CONTRIBUTING", "Contributing guide", "files"),
    Deliverable("F-SECURITY", "Security policy", "files"),
    Deliverable("F-CODEOWNERS", "Code owners", "files"),
    Deliverable("F-ISSUE-TEMPLATES", "Issue templates", "files"),
    Deliverable("F-PR-TEMPLATE", "Pull request template", "files"),
    Deliverable("F-PR-CONVENTIONS", "PR conventions check", "files"),
    Deliverable("F-SECRET-SCAN", "Secret scan workflow", "files"),
    Deliverable("F-CODEQL", "CodeQL workflow", "files"),
    Deliverable("F-DEPENDABOT", "Dependabot configuration", "files"),
    Deliverable("F-HYGIENE", "Repository hygiene files", "files"),
    Deliverable("F-MARKERS", "No unwritten sections", "files"),
    Deliverable("F-PATHS", "Nothing outside the allowed paths", "files"),
    Deliverable("G-LABELS", "Labels", "github"),
    Deliverable("G-MILESTONE", "Milestone v1.0.0", "github"),
    Deliverable("G-EPICS", "Phase epics", "github"),
    Deliverable("G-SUB-ISSUES", "Sub-issues", "github"),
    Deliverable("G-SCAFFOLD-ISSUE", "Scaffold sub-issue", "github"),
    Deliverable("G-RULESET", "Protect main ruleset", "github"),
    Deliverable("G-MERGE-SETTINGS", "Merge settings", "github"),
    Deliverable("G-SECRET-SCANNING", "Secret scanning", "github"),
    Deliverable("G-PUSH-PROTECTION", "Push protection", "github"),
    Deliverable("G-DEPENDABOT-ALERTS", "Dependabot alerts", "github"),
    Deliverable("G-DEPENDABOT-UPDATES", "Dependabot security updates", "github"),
    Deliverable("G-VULN-REPORTING", "Private vulnerability reporting", "github"),
    Deliverable("G-PR", "Docs pull request", "github"),
)

# The repository settings the owner may confirm when the credential in use cannot read them. Nothing else can
# be confirmed: an unverified item outside this list must be read.
CONFIRMABLE: tuple[str, ...] = ("G-RULESET", "G-MERGE-SETTINGS", "G-SECRET-SCANNING", "G-PUSH-PROTECTION",
                                "G-DEPENDABOT-ALERTS", "G-DEPENDABOT-UPDATES", "G-VULN-REPORTING")

_BY_ID = {d.id: d for d in DELIVERABLES}


def by_id(id: str) -> Deliverable:
    return _BY_ID[id]
