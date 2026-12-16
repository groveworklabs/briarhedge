"""Readers for checker_response/v1 and preview_request/v1, the two messages
Briarhedge decides, as the pinned parcel-desk tag records them.

A reader ignores properties it does not know. Only the verdict pass grants
permission, and only the decision allow means a preview was written: any other
value, recognised or not, does not. A document that cannot be read as the
message raises Malformed, and so does text PostgreSQL cannot store: U+0000, or
anything that is not UTF-8, such as a lone surrogate. The readers are
hand-written rather than schema validators, because the schemas reject an
unrecognised verdict, which the contract reads as a denial (ADR-0001).
"""

import json
import re
from dataclasses import dataclass
from typing import Any

VERDICTS = frozenset({"pass", "fail", "stale", "missing", "inconclusive"})
DECISIONS = frozenset({"allow", "deny", "review"})

DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
UTC_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")

# The optional answer fields each recognised decision requires and forbids.
ANSWER_FIELDS = {
    "patch_digest": DIGEST,
    "review_id": None,
    "expires_at": UTC_TIME,
    "preview_id": None,
}
REQUIRED = {
    "allow": {"patch_digest", "preview_id"},
    "review": {"patch_digest", "review_id", "expires_at"},
    "deny": set(),
}
FORBIDDEN = {
    "allow": {"review_id", "expires_at"},
    "review": {"preview_id"},
    "deny": {"review_id", "expires_at", "preview_id"},
}


class Malformed(ValueError):
    """The document cannot be read as the message."""


@dataclass(frozen=True)
class CheckerResponse:
    verdict: str
    patch: str
    patch_digest: str
    evidence_digest: str
    test_summary: str

    @property
    def passed(self) -> bool:
        """Only pass grants permission; every other verdict denies."""
        return self.verdict == "pass"


@dataclass(frozen=True)
class Answer:
    decision: str
    decision_id: str
    policy_revision: str
    reason: str
    patch_digest: str | None
    review_id: str | None
    expires_at: str | None
    preview_id: str | None

    @property
    def written(self) -> bool:
        """Only allow means the preview was written."""
        return self.decision == "allow"


@dataclass(frozen=True)
class PreviewRequest:
    project: str
    operation_id: str
    answer: Answer | None


def read_checker_response(raw: str | bytes) -> CheckerResponse:
    document = _load(raw, "checker_response/v1")
    return CheckerResponse(
        verdict=_text(document, "verdict"),
        patch=_text(document, "patch"),
        patch_digest=_text(document, "patch_digest", DIGEST),
        evidence_digest=_text(document, "evidence_digest", DIGEST),
        test_summary=_text(document, "test_summary", max_length=4096),
    )


def read_preview_request(raw: str | bytes) -> PreviewRequest:
    document = _load(raw, "preview_request/v1")
    answer = None
    if "answer" in document:
        answer = _read_answer(document["answer"])
    return PreviewRequest(
        project=_text(document, "project", min_length=1),
        operation_id=_text(document, "operation_id", min_length=1),
        answer=answer,
    )


def _read_answer(answer: object) -> Answer:
    if not isinstance(answer, dict):
        raise Malformed("answer is not an object")
    decision = _text(answer, "decision")
    optional = {
        name: _text(answer, name, pattern, min_length=1) if name in answer else None
        for name, pattern in ANSWER_FIELDS.items()
    }
    present = {name for name, value in optional.items() if value is not None}
    if decision in DECISIONS and (
        REQUIRED[decision] - present or FORBIDDEN[decision] & present
    ):
        raise Malformed(f"answer fields do not fit the decision {decision}")
    return Answer(
        decision=decision,
        decision_id=_text(answer, "decision_id", min_length=1),
        policy_revision=_text(answer, "policy_revision", min_length=1),
        reason=_text(answer, "reason", min_length=1),
        patch_digest=optional["patch_digest"],
        review_id=optional["review_id"],
        expires_at=optional["expires_at"],
        preview_id=optional["preview_id"],
    )


def _load(raw: str | bytes, marker: str) -> dict[str, Any]:
    try:
        document = json.loads(raw)
    except ValueError as error:  # JSONDecodeError and UnicodeDecodeError
        raise Malformed(f"not JSON: {error}") from None
    if not isinstance(document, dict) or document.get("message") != marker:
        raise Malformed(f"not a {marker} message")
    return document


def _text(
    document: dict[str, Any],
    name: str,
    pattern: re.Pattern[str] | None = None,
    *,
    min_length: int = 0,
    max_length: int | None = None,
) -> str:
    value = document.get(name)
    if (
        not isinstance(value, str)
        or len(value) < min_length
        or (max_length is not None and len(value) > max_length)
        or (pattern is not None and not pattern.fullmatch(value))
        or not _storable(value)
    ):
        raise Malformed(f"{name} is missing or not as the message defines it")
    return value


def _storable(value: str) -> bool:
    """Whether PostgreSQL can store the text: UTF-8 without U+0000."""
    try:
        value.encode()
    except UnicodeEncodeError:
        return False
    return "\x00" not in value
