"""Scaffold markers: the comments that flag a section still to be written, and the first-session banner.

A marker is a line matching `<!--\\s*scaffold:` or `^\\s*#\\s*scaffold:`. The banner's own two lines are not markers.
"""

import re

BANNER_BEGIN = "<!-- scaffold:banner -->"
BANNER_END = "<!-- scaffold:banner-end -->"

_MARKER = re.compile(r"<!--\s*scaffold:|^\s*#\s*scaffold:")
_WRITE_LINE = re.compile(r"^.*<!--\s*scaffold:write\b.*$", re.MULTILINE)


def find_markers(text: str) -> list[tuple[int, str]]:
    """(1-based line number, line) of every marker line in `text`."""
    return [(n, line) for n, line in enumerate(text.splitlines(), 1)
            if _MARKER.search(line) and line.strip() not in (BANNER_BEGIN, BANNER_END)]


def strip_banner(text: str) -> str:
    """`text` without the banner block and the blank line after it; unchanged if it has no complete banner."""
    lines = text.splitlines(keepends=True)
    stripped = [line.strip() for line in lines]
    if BANNER_BEGIN not in stripped:
        return text
    start = stripped.index(BANNER_BEGIN)
    if BANNER_END not in stripped[start:]:
        return text
    end = stripped.index(BANNER_END, start) + 1
    if end < len(lines) and not stripped[end]:
        end += 1
    return "".join(lines[:start] + lines[end:])


def fixed_chunks(template_text: str) -> list[str]:
    """The fixed text of a template: the stripped text between its `scaffold:write` lines, empty chunks dropped."""
    return [chunk.strip() for chunk in _WRITE_LINE.split(template_text) if chunk.strip()]
