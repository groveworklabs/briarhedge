"""Required sections of the written documents, recognised by heading keywords so that wording may vary.

Only ATX headings outside fenced code blocks count. A keyword matches a heading case-insensitively and must not
be preceded or followed by a letter. A section runs to the next heading of the same or a higher level, its
subsections included, and is present only if it holds a non-blank line that is not a heading.

A level-1 heading that is the document's only one is its title and counts for no section. Each heading counts for
at most one required section, assigned so that as many sections as possible are present (a bipartite matching).
Where a heading could serve several, it prefers the one whose keyword comes first in it, so a missing section is
reported under its own name: `## Architecture and Data Model` is the architecture section, not the scope one.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

REQUIRED: dict[str, dict[str, tuple[str, ...]]] = {
    "product": {
        "problem": ("problem", "pain", "why"),
        "users": ("user", "users", "audience", "customer", "customers", "who"),
        "scope": ("model", "scope", "strategy", "edition", "editions", "includes"),
        "guarantees": ("guarantee", "guarantees", "invariant", "invariants", "non-negotiable", "principle",
                       "principles"),
        "architecture": ("architecture", "data model", "design"),
        "non-goals": ("non-goal", "non-goals", "out of scope", "not building"),
    },
    "adr": {
        "context": ("context", "background"),
        "decision": ("decision",),
        "alternatives": ("alternative", "alternatives", "considered", "rejected", "options"),
        "consequences": ("consequence", "consequences", "trade-off", "trade-offs", "tradeoffs"),
        "review": ("review", "challenge"),
    },
    "agents": {
        "architecture": ("architecture", "boundary", "boundaries"),
        "invariants": ("invariant", "invariants", "non-negotiable", "guarantees"),
        "discipline": ("discipline", "codegen", "hygiene", "verification", "engineering", "conventions"),
        "workflow": ("git", "branch", "branching", "pull request"),
    },
    "readme": {
        "why": ("why", "problem", "motivation", "about"),
        "architecture": ("architecture",),
        "capabilities": ("capability", "capabilities", "features", "scope"),
        "stack": ("stack", "technology", "technologies", "built with"),
        "documentation": ("documentation", "docs"),
        "license": ("license", "licence"),
    },
}

_HEADING = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*))?")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
_LETTER = r"[^\W\d_]"


def missing_sections(markdown: str, required: Mapping[str, tuple[str, ...]]) -> list[str]:
    """The keys of `required`, in order, left without a heading when each heading serves at most one section."""
    choices = [_choices(text, required) for text in _written_headings(markdown)]
    owner: dict[str, int] = {}                 # section key -> index of the heading that serves it

    def place(h: int, tried: set[str]) -> bool:  # an augmenting path from heading h
        for key in choices[h]:
            if key not in tried:
                tried.add(key)
                if key not in owner or place(owner[key], tried):
                    owner[key] = h
                    return True
        return False

    for h in range(len(choices)):
        place(h, set())
    return [key for key in required if key not in owner]


def _written_headings(markdown: str) -> list[str]:
    """The text of every heading whose section has content, except a lone level-1 title."""
    lines = markdown.splitlines()
    headings = _headings(lines)
    heading_lines = {i for i, _, _ in headings}
    level_one = [k for k, (_, level, _) in enumerate(headings) if level == 1]
    title = level_one[0] if len(level_one) == 1 else None
    written = []
    for k, (i, level, text) in enumerate(headings):
        end = next((j for j, other, _ in headings[k + 1:] if other <= level), len(lines))
        if k != title and any(lines[n].strip() and n not in heading_lines for n in range(i + 1, end)):
            written.append(text)
    return written


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """(line index, level, text) of every ATX heading outside fenced code blocks."""
    found: list[tuple[int, int, str]] = []
    fence = ""
    for i, line in enumerate(lines):
        f = _FENCE.match(line)
        if fence:
            if f and f.group(1)[0] == fence[0] and len(f.group(1)) >= len(fence) and not f.group(2).strip():
                fence = ""
        elif f and not (f.group(1)[0] == "`" and "`" in f.group(2)):    # a backtick fence's info has no backtick
            fence = f.group(1)
        elif h := _HEADING.fullmatch(line):
            found.append((i, len(h.group(1)), h.group(2) or ""))
    return found


def _choices(heading: str, required: Mapping[str, tuple[str, ...]]) -> list[str]:
    """The sections `heading` matches, the one whose keyword comes first in it first (then in table order)."""
    found = []
    for order, (key, words) in enumerate(required.items()):
        starts = [m.start() for w in words
                  if (m := re.search(rf"(?<!{_LETTER}){re.escape(w)}(?!{_LETTER})", heading, re.IGNORECASE))]
        if starts:
            found.append((min(starts), order, key))
    return [key for _, _, key in sorted(found)]
