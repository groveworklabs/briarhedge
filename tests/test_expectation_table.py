"""The expectation table covers every tool, principal, environment and evidence
state, maps every row of the brief's decision table, and agrees with itself.

The rows are checked by hand; these tests catch a slip and never decide a row.
expectations/README.md explains each column and value.
"""

import csv
import importlib.util
from pathlib import Path

from briarhedge.calls import acts_on

TABLE = Path(__file__).parent.parent / "expectations" / "decision-table.csv"
COLUMNS = [
    "id",
    "brief_row",
    "principal",
    "project",
    "environment",
    "tool",
    "operation",
    "evidence",
    "decision",
    "reason",
    "effect",
]

# The configuration the rows assume: each principal's project and environment.
SCOPE = {("agent-a", "parcel-desk"): "demo", ("agent-b", "parcel-desk"): "sandbox"}
TOOLS = {"read_receipt", "check_patch", "publish_preview"}
OPERATIONS = {
    "new",
    "pending",
    "pending-expired",
    "approved",
    "approved-expired",
    "approved-old-revision",
    "rejected",
    "completed",
    "other-principal",
}
EVIDENCE = {
    "not-asked",
    "pass",
    "pass-other-digests",
    "fail",
    "stale",
    "missing",
    "inconclusive",
    "unrecognised",
    "malformed",
    "unavailable",
}
# Each reason belongs to one decision.
REASONS = {
    "declared": "allow",
    "approved": "allow",
    "completed": "allow",
    "review-required": "review",
    "review-pending": "review",
    "review-expired": "review",
    "policy-revision-changed": "review",
    "other-project": "deny",
    "undeclared-tool": "deny",
    "other-principal": "deny",
    "rejected": "deny",
    "no-receipt-access": "deny",
    "stale-digests": "deny",
    "verdict-fail": "deny",
    "verdict-stale": "deny",
    "verdict-missing": "deny",
    "verdict-inconclusive": "deny",
    "verdict-unrecognised": "deny",
    "checker-malformed": "error",
    "checker-unavailable": "error",
}
# The decisions each effect can follow.
EFFECTS = {
    "returns-receipt": {"allow"},
    "returns-verdict": {"allow"},
    "writes-preview": {"allow"},
    "returns-existing-preview": {"allow"},
    "opens-review": {"review"},
    "returns-same-review": {"review"},
    "opens-new-review": {"review"},
    "returns-rejection": {"deny"},
    "none": {"deny", "error"},
}
# The brief's decision table, by row number, and the decisions each row allows.
BRIEF = {
    1: {"allow"},
    2: {"allow"},
    3: {"review"},
    4: {"review"},
    5: {"allow"},
    6: {"deny"},
    7: {"review"},
    8: {"deny"},
    9: {"deny"},
    10: {"allow", "deny"},
}

ROWS = list(csv.DictReader(TABLE.read_text(encoding="utf-8").splitlines()))


def problems_in(row: dict[str, str]) -> list[str]:
    problems = []
    if row["environment"] != SCOPE.get((row["principal"], row["project"]), ""):
        problems.append("environment is not the principal's for that project")
    if row["tool"] not in TOOLS:
        problems.append(f"unknown tool {row['tool']!r}")
    if row["tool"] == "publish_preview":
        if row["operation"] not in OPERATIONS:
            problems.append(f"unknown operation state {row['operation']!r}")
    elif row["operation"]:
        problems.append("only publish_preview has an operation")
    if row["evidence"] not in EVIDENCE:
        problems.append(f"unknown evidence state {row['evidence']!r}")
    if REASONS.get(row["reason"]) != row["decision"]:
        problems.append(f"reason {row['reason']!r} does not go with the decision")
    if row["decision"] not in EFFECTS.get(row["effect"], set()):
        problems.append(f"effect {row['effect']!r} does not go with the decision")
    if row["brief_row"] and row["decision"] not in BRIEF[int(row["brief_row"])]:
        problems.append("decision differs from the brief row it maps to")
    return [f"row {row['id']}: {problem}" for problem in problems]


def test_every_row_is_consistent() -> None:
    assert list(ROWS[0]) == COLUMNS
    ids = [int(row["id"]) for row in ROWS]
    assert ids == sorted(set(ids)), "row IDs must be unique and increasing"
    assert [problem for row in ROWS for problem in problems_in(row)] == []


def test_every_tool_principal_environment_and_evidence_state_has_rows() -> None:
    assert {row["principal"] for row in ROWS} == {p for p, _ in SCOPE}
    assert {row["environment"] for row in ROWS} - {""} == set(SCOPE.values())
    assert {row["tool"] for row in ROWS} == TOOLS
    assert {row["operation"] for row in ROWS} - {""} == OPERATIONS
    assert {row["evidence"] for row in ROWS} == EVIDENCE
    assert {row["decision"] for row in ROWS} == {"allow", "deny", "review", "error"}
    assert {row["reason"] for row in ROWS} == set(REASONS)
    assert {row["effect"] for row in ROWS} == set(EFFECTS)


def test_every_brief_row_maps_to_a_row() -> None:
    assert {int(row["brief_row"]) for row in ROWS if row["brief_row"]} == set(BRIEF)


def test_the_gateway_acts_on_every_answer_the_table_expects_from_opa() -> None:
    # The facts the gateway gives OPA, as `make policy-test` builds them.
    spec = importlib.util.spec_from_file_location(
        "opa_tests", TABLE.with_name("opa_tests.py")
    )
    assert spec is not None and spec.loader is not None
    opa_tests = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(opa_tests)

    unacted = [
        row["id"]
        for row in ROWS
        if opa_tests.decided_by_opa(row)
        and not acts_on(opa_tests.policy_input(row), row["decision"], row["reason"])
    ]
    assert unacted == []
