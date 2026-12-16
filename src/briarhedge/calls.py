"""Decides and records read_receipt and check_patch calls.

Each call asks OPA first, with the database's clock as its time, and touches the
checker runner only when OPA allows, so a denied call never runs the checker.
check_patch asks the checker afresh every time. Every call, whatever its
outcome, then writes one action record and one decision in one transaction; the
decision carries the policy revision OPA reported. A call OPA could not decide,
or whose checker gave no readable answer, is recorded as an operational error
and blocked. No database connection is held while OPA or the runner works.
"""

from dataclasses import dataclass
from datetime import UTC
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from briarhedge import evidence, policy
from briarhedge.config import Config, Environment
from briarhedge.messages import Malformed
from briarhedge.tables import action_records, decisions

ROLE = "briarhedge_gateway"


@dataclass(frozen=True)
class Services:
    config: Config
    database: AsyncEngine
    # Its base URL is OPA's.
    opa: httpx.AsyncClient
    runners: httpx.AsyncClient


@dataclass(frozen=True)
class Outcome:
    outcome: str
    reason: str
    policy_revision: str | None


class Blocked(Exception):
    """An operational error: the call is blocked, and recorded as such."""

    def __init__(self, reason: str, decision_id: UUID) -> None:
        super().__init__(f"blocked: {reason} (decision {decision_id})")
        self.reason = reason
        self.decision_id = decision_id


def database(url: str) -> AsyncEngine:
    """An engine that acts as the gateway's role on every connection, whatever
    the login, so the gateway holds only that role's privileges."""
    return create_async_engine(url, connect_args={"options": f"-c role={ROLE}"})


async def read_receipt(
    services: Services, principal: str, project: str
) -> dict[str, str]:
    environment = services.config.environment(principal, project)
    outcome = await _decide(services, principal, "read_receipt", project, environment)
    answer: dict[str, str] = {}
    if outcome.outcome == "allow" and environment is not None:
        try:
            answer["receipt"] = await evidence.receipt(services.runners, environment[1])
        except (evidence.Unavailable, Malformed) as error:
            outcome = _checker_error(error, outcome)
    record = _record(principal, "read_receipt", project, environment)
    return await _answer(services, record, outcome, answer)


async def check_patch(
    services: Services, principal: str, project: str
) -> dict[str, str]:
    environment = services.config.environment(principal, project)
    outcome = await _decide(services, principal, "check_patch", project, environment)
    answer: dict[str, str] = {}
    record = _record(principal, "check_patch", project, environment)
    if outcome.outcome == "allow" and environment is not None:
        try:
            checked = await evidence.check(services.runners, environment[1])
        except (evidence.Unavailable, Malformed) as error:
            outcome = _checker_error(error, outcome)
        else:
            digests = {
                "patch_digest": checked.patch_digest,
                "evidence_digest": checked.evidence_digest,
            }
            record |= digests
            answer = {
                "verdict": checked.verdict,
                **digests,
                "test_summary": checked.test_summary,
            }
    return await _answer(services, record, outcome, answer)


async def _decide(
    services: Services,
    principal: str,
    tool: str,
    project: str,
    environment: tuple[str, Environment] | None,
) -> Outcome:
    async with services.database.connect() as connection:
        now = (await connection.execute(select(func.clock_timestamp()))).scalar_one()
    policy_input = {
        "principal": principal,
        "tool": tool,
        "project": project,
        "time": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }
    try:
        decided = await policy.decide(services.opa, policy_input)
    except policy.PolicyError:
        return Outcome("error", "policy-unavailable", None)
    if decided.outcome == "allow" and environment is None:
        # The policy and the configuration disagree; the narrower one wins.
        return Outcome("deny", "other-project", decided.policy_revision)
    return Outcome(decided.outcome, decided.reason, decided.policy_revision)


def _checker_error(error: Exception, decided: Outcome) -> Outcome:
    reason = (
        "checker-malformed" if isinstance(error, Malformed) else "checker-unavailable"
    )
    return Outcome("error", reason, decided.policy_revision)


def _record(
    principal: str,
    tool: str,
    project: str,
    environment: tuple[str, Environment] | None,
) -> dict[str, Any]:
    return {
        "principal": principal,
        "tool": tool,
        "arguments": {"project": project},
        "project": project,
        "environment": environment and environment[0],
    }


async def _answer(
    services: Services,
    record: dict[str, Any],
    outcome: Outcome,
    answer: dict[str, str],
) -> dict[str, str]:
    async with services.database.begin() as connection:
        record_id = await connection.scalar(
            insert(action_records)
            .values(record)
            .returning(action_records.c.action_record_id)
        )
        decision_id = await connection.scalar(
            insert(decisions)
            .values(
                action_record_id=record_id,
                outcome=outcome.outcome,
                reason=outcome.reason,
                policy_revision=outcome.policy_revision,
            )
            .returning(decisions.c.decision_id)
        )
    if outcome.outcome == "error":
        raise Blocked(outcome.reason, decision_id)
    if outcome.outcome != "allow":
        return {
            "decision": outcome.outcome,
            "decision_id": str(decision_id),
            "reason": outcome.reason,
        }
    return {"decision": "allow", "decision_id": str(decision_id), **answer}
