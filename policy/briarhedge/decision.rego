# METADATA
# description: |
#   Briarhedge's decision on one tool call: allow, deny or review, with a reason
#   code from expectations/README.md. The gateway supplies the input:
#     principal, tool, project: the call;
#     time: the decision time, RFC 3339 in UTC, from the database's clock;
#     operation: publish_preview's stored operation, if any: its principal,
#       state (open, completed or rejected) and first digests;
#     review: the operation's open review, if any: expires_at, and approved,
#       true once a reviewer approved it;
#     evidence: the checker's answer in this call, if asked: its verdict and
#       digests.
#   The gateway decides what no policy can: a checker answer it cannot read,
#   and an approval given under another policy revision.
package briarhedge

# METADATA
# entrypoint: true
decision := _deny("other-project") if {
	not _member
} else := _deny("undeclared-tool") if {
	not _declared
} else := _allow("declared") if {
	input.tool in {"read_receipt", "check_patch"}
} else := _deny("other-principal") if {
	input.operation
	not _own_operation
} else := _deny("rejected") if {
	input.operation.state == "rejected"
} else := _allow("completed") if {
	input.operation.state == "completed"
	"read_receipt" in _tools
} else := _deny("no-receipt-access") if {
	input.operation.state == "completed"
} else := _deny(_verdict_reason) if {
	not _passed
} else := _deny("stale-digests") if {
	input.operation
	not _same_digests
} else := _review("review-required") if {
	not input.review
} else := _review("review-expired") if {
	not _current
} else := _allow("approved") if {
	input.review.approved == true
	input.operation.state == "open"
} else := _review("review-pending")

# Each check is a rule that holds only when its input is present and right, and
# is negated where it must deny: `not x in xs`, or `!=`, on a missing input
# field is undefined rather than true, and would let the call through.

_member if input.project in object.keys(object.get(data.briarhedge.members, input.principal, {}))

_tools := data.briarhedge.members[input.principal][input.project]

_declared if input.tool in _tools

_own_operation if input.operation.principal == input.principal

_passed if input.evidence.verdict == "pass"

_same_digests if {
	input.evidence.patch_digest == input.operation.patch_digest
	input.evidence.evidence_digest == input.operation.evidence_digest
}

_current if time.parse_rfc3339_ns(input.time) < time.parse_rfc3339_ns(input.review.expires_at)

default _verdict_reason := "verdict-unrecognised"

_verdict_reason := sprintf("verdict-%s", [input.evidence.verdict]) if {
	input.evidence.verdict in {"fail", "stale", "missing", "inconclusive"}
}

_allow(reason) := {"outcome": "allow", "reason": reason}

_deny(reason) := {"outcome": "deny", "reason": reason}

_review(reason) := {"outcome": "review", "reason": reason}
