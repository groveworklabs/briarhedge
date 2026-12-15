# METADATA
# description: >-
#   Briarhedge's decision on one tool call. Until the decision table arrives
#   (#6), it denies every call.
package briarhedge

# METADATA
# entrypoint: true
default decision := {"outcome": "deny", "reason": "no rule allows this call yet"}
