"""Write one `opa test` case per row of the expectation table that OPA decides.

Usage: python expectations/opa_tests.py OUTPUT.rego

Each row's operation and evidence states become the facts the gateway would
give OPA (see policy/briarhedge/decision.rego). Rows decided by the gateway are
left out: an `error` row, whose checker answer was never readable, and a
`policy-revision-changed` row, since no policy can know its own revision. The
output is written outside policy/, so the bundle never holds its answers.
"""

import csv
import json
import sys
from pathlib import Path
from typing import Any

TABLE = Path(__file__).parent / "decision-table.csv"
TIME = "2026-12-15T10:00:00Z"
LATER = "2026-12-15T10:10:00Z"
EARLIER = "2026-12-15T09:50:00Z"
FIRST = {"patch_digest": "sha256:" + "a" * 64, "evidence_digest": "sha256:" + "b" * 64}
OTHER = {"patch_digest": "sha256:" + "c" * 64, "evidence_digest": "sha256:" + "d" * 64}
OTHER_PRINCIPAL = {"agent-a": "agent-b", "agent-b": "agent-a"}
REVIEWS = {
    "pending": {"expires_at": LATER, "approved": False},
    "pending-expired": {"expires_at": EARLIER, "approved": False},
    "approved": {"expires_at": LATER, "approved": True},
    "approved-expired": {"expires_at": EARLIER, "approved": True},
}


def decided_by_opa(row: dict[str, str]) -> bool:
    return row["decision"] != "error" and row["reason"] != "policy-revision-changed"


def policy_input(row: dict[str, str]) -> dict[str, Any]:
    facts: dict[str, Any] = {
        "principal": row["principal"],
        "tool": row["tool"],
        "project": row["project"],
        "time": TIME,
    }
    state = row["operation"]
    if state not in ("", "new"):
        owner = row["principal"]
        if state == "other-principal":
            owner = OTHER_PRINCIPAL[owner]
        status = state if state in ("rejected", "completed") else "open"
        facts["operation"] = {"principal": owner, "state": status, **FIRST}
    if state in REVIEWS:
        facts["review"] = REVIEWS[state]
    evidence = row["evidence"]
    if evidence != "not-asked":
        verdict = {"pass-other-digests": "pass", "unrecognised": "x-unknown-verdict"}
        digests = OTHER if evidence == "pass-other-digests" else FIRST
        facts["evidence"] = {"verdict": verdict.get(evidence, evidence), **digests}
    return facts


def rego_test(row: dict[str, str]) -> str:
    expected = {"outcome": row["decision"], "reason": row["reason"]}
    return (
        f"# Row {row['id']}: {row['principal']} {row['tool']} {row['project']},"
        f" operation {row['operation'] or '-'}, evidence {row['evidence']}\n"
        f"test_row_{row['id']} if {{\n"
        f"\tbriarhedge.decision == {json.dumps(expected)}"
        f" with input as {json.dumps(policy_input(row))}\n"
        "}\n"
    )


def main(output: Path) -> None:
    rows = list(csv.DictReader(TABLE.read_text(encoding="utf-8").splitlines()))
    tests = [rego_test(row) for row in rows if decided_by_opa(row)]
    header = "# Generated from expectations/decision-table.csv; never edit or commit.\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        header + "package briarhedge_expectations_test\n\n"
        "import data.briarhedge\n\n" + "\n".join(tests),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
