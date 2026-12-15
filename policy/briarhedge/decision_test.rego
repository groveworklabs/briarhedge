package briarhedge_test

import data.briarhedge

test_every_call_is_denied if {
	briarhedge.decision.outcome == "deny"
}
