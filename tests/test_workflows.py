"""Every GitHub Actions workflow keeps the hardening this repository requires."""

import re
from pathlib import Path

WORKFLOWS = sorted(Path(__file__).parent.parent.glob(".github/workflows/*.y*ml"))


def test_every_workflow_is_hardened() -> None:
    assert WORKFLOWS, "no workflow found, so nothing was checked"

    for workflow in WORKFLOWS:
        text = workflow.read_text(encoding="utf-8")
        name = workflow.name

        # Least privilege: the workflow grants read access to contents and
        # nothing else; a job that needs more asks for it itself.
        assert re.search(r"^permissions:\n  contents: read\n(?!  )", text, re.M), (
            f"{name}: top-level permissions must be exactly 'contents: read'"
        )
        assert re.search(
            r"^concurrency:\n  group: .+\n  cancel-in-progress: .+$", text, re.M
        ), f"{name}: needs a concurrency group that cancels superseded runs"
        for action in re.findall(r"^\s*(?:- )?uses:\s*(\S+)", text, re.M):
            assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", action), (
                f"{name}: pin {action} to a full commit SHA"
            )
