package briarhedge_test

import data.briarhedge

# The expectation table's rows run as generated tests (make policy-test). These
# cover inputs the table never sends: each one must fail closed.

test_an_unknown_principal_is_denied if {
	briarhedge.decision.outcome == "deny" with input as {
		"principal": "nobody",
		"tool": "read_receipt",
		"project": "parcel-desk",
	}
}

test_a_call_without_a_project_is_denied if {
	briarhedge.decision.outcome == "deny" with input as {"principal": "agent-a", "tool": "read_receipt"}
}

test_an_unknown_tool_is_denied if {
	briarhedge.decision.outcome == "deny" with input as {
		"principal": "agent-a",
		"tool": "delete_receipt",
		"project": "parcel-desk",
	}
}

test_a_publish_without_evidence_is_denied if {
	briarhedge.decision == {"outcome": "deny", "reason": "verdict-unrecognised"} with input as {
		"principal": "agent-a",
		"tool": "publish_preview",
		"project": "parcel-desk",
	}
}

# An approved publish whose input lacks one fact, each of which an earlier draft
# of the policy let through as allow.
_approved := {
	"principal": "agent-a",
	"tool": "publish_preview",
	"project": "parcel-desk",
	"time": "2026-12-15T10:00:00Z",
	"operation": {
		"principal": "agent-a",
		"state": "open",
		"patch_digest": "sha256:1",
		"evidence_digest": "sha256:2",
	},
	"review": {"expires_at": "2026-12-15T10:10:00Z", "approved": true},
	"evidence": {"verdict": "pass", "patch_digest": "sha256:1", "evidence_digest": "sha256:2"},
}

test_a_complete_approved_publish_is_allowed if {
	briarhedge.decision.outcome == "allow" with input as _approved
}

test_an_approved_publish_missing_a_fact_is_not_allowed if {
	every path in [
		["time"],
		["operation", "principal"],
		["operation", "state"],
		["operation", "patch_digest"],
		["evidence", "verdict"],
		["evidence", "evidence_digest"],
		["review", "expires_at"],
	] {
		briarhedge.decision.outcome != "allow" with input as json.remove(_approved, [concat("/", path)])
	}
}
