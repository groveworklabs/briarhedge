"""Briarhedge's readers give every case in the pinned cases file the outcome it
expects, also with an unknown property added at each object level, and report
a document they cannot read as malformed (parcel-desk's docs/CONFORMANCE.md)."""

import copy
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from briarhedge.messages import (
    DECISIONS,
    VERDICTS,
    Malformed,
    read_checker_response,
    read_preview_request,
)

CONTRACT = Path(__file__).parent.parent / ".parcel-desk" / "contract"
assert CONTRACT.is_dir(), "run `make parcel-desk` to clone the pinned tag"

READ = {"checker_response", "preview_request"}
CASES = [
    case
    for case in json.loads((CONTRACT / "cases.json").read_text(encoding="utf-8"))[
        "cases"
    ]
    if case["example"].split("/")[1] in READ
]
PASS = "messages/checker_response/v1/examples/accept/pass.json"
ALLOW = "messages/preview_request/v1/examples/accept/answer-allow.json"
REVIEW = "messages/preview_request/v1/examples/accept/answer-review.json"
DENY = "messages/preview_request/v1/examples/accept/answer-deny.json"
UNKNOWN_DECISION = "messages/preview_request/v1/examples/deny/unknown-decision.json"
DROP = object()


def example(path: str) -> dict[str, Any]:
    document: dict[str, Any] = json.loads((CONTRACT / path).read_text("utf-8"))
    return document


def change(fields: dict[str, Any], changes: dict[str, object]) -> None:
    """Replace each named field, or remove it when its value is DROP."""
    for name, value in changes.items():
        if value is DROP:
            del fields[name]
        else:
            fields[name] = value


def variant(path: str, **changes: object) -> str:
    document = example(path)
    change(document, changes)
    return json.dumps(document)


def answer(path: str, **changes: object) -> str:
    document = example(path)
    change(document["answer"], changes)
    return json.dumps(document)


def accepts(message: str, document: dict[str, Any]) -> bool:
    """True when the reader recognises every value that can grant permission,
    False when it denies one. A malformed document raises."""
    raw = json.dumps(document)
    if message == "checker_response":
        return read_checker_response(raw).verdict in VERDICTS
    read = read_preview_request(raw).answer
    return read is None or read.decision in DECISIONS


def object_locations(
    document: object, location: tuple[str | int, ...] = ()
) -> Iterator[tuple[str | int, ...]]:
    if isinstance(document, dict):
        yield location
        for name, value in document.items():
            yield from object_locations(value, (*location, name))
    elif isinstance(document, list):
        for index, item in enumerate(document):
            yield from object_locations(item, (*location, index))


def test_both_messages_have_cases() -> None:
    assert {case["example"].split("/")[1] for case in CASES} == READ


@pytest.mark.parametrize("case", CASES, ids=[case["example"] for case in CASES])
def test_every_case_gets_its_expected_outcome(case: dict[str, str]) -> None:
    message = case["example"].split("/")[1]
    document = example(case["example"])
    if case["outcome"] == "deny":
        assert not accepts(message, document)
        return

    assert accepts(message, document)
    for location in object_locations(document):
        changed = copy.deepcopy(document)
        target: Any = changed
        for step in location:
            target = target[step]
        target["x_unknown_property"] = True
        assert accepts(message, changed), location


@pytest.mark.parametrize("verdict", [*sorted(VERDICTS), "x-unknown-verdict", "PASS"])
def test_only_the_verdict_pass_grants_permission(verdict: str) -> None:
    read = read_checker_response(variant(PASS, verdict=verdict))

    assert read.passed == (verdict == "pass")


@pytest.mark.parametrize("path", [ALLOW, REVIEW, DENY, UNKNOWN_DECISION])
def test_only_the_decision_allow_means_a_preview_was_written(path: str) -> None:
    read = read_preview_request(json.dumps(example(path))).answer

    assert read is not None
    assert read.written == (path == ALLOW)


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(b"{", id="not JSON"),
        pytest.param(b"\xff", id="not UTF-8"),
        pytest.param(b"[]", id="not an object"),
        pytest.param(variant(PASS, message=DROP), id="no marker"),
        pytest.param(variant(PASS, message="checker_response/v2"), id="other marker"),
        pytest.param(variant(PASS, verdict=DROP), id="no verdict"),
        pytest.param(variant(PASS, verdict=True), id="verdict not text"),
        pytest.param(variant(PASS, patch=None), id="patch not text"),
        pytest.param(variant(PASS, patch_digest="sha256:abc"), id="short digest"),
        pytest.param(
            variant(PASS, evidence_digest="SHA256:" + "a" * 64), id="digest prefix"
        ),
        pytest.param(variant(PASS, test_summary="x" * 4097), id="long summary"),
        # Text PostgreSQL cannot store, or that is not UTF-8.
        pytest.param(variant(PASS, patch="diff\x00\n"), id="NUL in the patch"),
        pytest.param(variant(PASS, test_summary="pass\x00"), id="NUL in the summary"),
        pytest.param(variant(PASS, patch="diff \ud800\n"), id="lone surrogate"),
    ],
)
def test_an_unreadable_checker_answer_is_malformed(raw: str | bytes) -> None:
    with pytest.raises(Malformed):
        read_checker_response(raw)


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(variant(REVIEW, project=DROP), id="no project"),
        pytest.param(variant(REVIEW, operation_id=""), id="empty operation"),
        pytest.param(variant(REVIEW, answer="allow"), id="answer not object"),
        pytest.param(answer(REVIEW, decision_id=DROP), id="no decision ID"),
        pytest.param(answer(REVIEW, reason=""), id="empty reason"),
        pytest.param(answer(REVIEW, review_id=DROP), id="review without ID"),
        pytest.param(answer(REVIEW, preview_id="p-1"), id="review with preview"),
        pytest.param(answer(ALLOW, preview_id=DROP), id="allow without preview"),
        pytest.param(
            answer(ALLOW, expires_at="2026-12-15T10:10:00Z"), id="allow with expiry"
        ),
        pytest.param(answer(DENY, review_id="r-1"), id="deny with review"),
        pytest.param(
            answer(REVIEW, expires_at="2026-12-15T10:10:00+00:00"), id="expiry not Z"
        ),
    ],
)
def test_an_unreadable_preview_request_is_malformed(raw: str | bytes) -> None:
    with pytest.raises(Malformed):
        read_preview_request(raw)
