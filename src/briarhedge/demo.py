"""The standalone demo: the brief's parts 1 and 3, scripted, with no model.

One script plays both people. As the agent it calls the gateway's MCP endpoint
with the agent's token; as the reviewer it signs in to the review page with the
reviewer's password. One person holding both makes each review a confirmation,
not a two-person control (SECURITY.md).

1. The agent reads the seeded receipt, applies patch A, checks it and requests
   its preview: the request waits for review. The reviewer approves it, after
   the agent's token is refused at the review page's sign-in.
2. The agent changes its checkout to patch B and repeats the request: denied as
   stale, and no preview is listed.
3. Patch B, requested under a new operation ID and approved, is written, but
   the answer to that first delivery is lost. Repeated under the same operation
   ID, the call returns the preview: exactly one, which the read-only listing
   shows.
4. A third request is rejected; repeating it returns the rejection and writes
   nothing.

Every outcome is checked, and any other ends the demo with an error. Each run
uses new operation IDs. The decision-log service prints the log afterwards.
"""

import os
import re
import shutil
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import anyio
import httpx
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from briarhedge.calls import REASONS

PROJECT = "parcel-desk"
REVIEWER = "reviewer"
# Patch B: patch A and one more line, so it still passes but is another patch.
PATCH_B_FILE = Path("src/parcel_desk/receipts.py")
PATCH_B_LINE = "# Patch B: the same receipt, one more line.\n"


class Failed(Exception):
    """An outcome the demo did not expect."""


def expect(holds: bool, message: str) -> None:
    if not holds:
        raise Failed(message)


def say(text: str = "") -> None:
    print(text, flush=True)


def loopback(url: str) -> str:
    """The Host a client on the machine would send. The services refuse any
    other Host, and this client reaches them by their Compose names."""
    return f"127.0.0.1:{urlsplit(url).port}"


class LoseNextAnswer(httpx2.AsyncBaseTransport):
    """Delivers every request, but once armed loses the answer to the next tool
    call: the gateway acts on the call, and the agent never hears back."""

    def __init__(self, inner: httpx2.AsyncBaseTransport) -> None:
        self.inner = inner
        self.armed = False

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        response = await self.inner.handle_async_request(request)
        if self.armed and b'"tools/call"' in request.content:
            self.armed = False
            # The gateway has answered in full before the answer is lost.
            await response.aread()
            await response.aclose()
            raise httpx2.ReadError("the answer was lost", request=request)
        return response


class Reviewer:
    """The review page, through its forms, as a browser would use it."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def _csrf(self, path: str) -> str:
        page = await self.client.get(path)
        found = re.search(r'name="csrf" value="([^"]+)"', page.text)
        expect(found is not None, f"no form at {path} ({page.status_code})")
        assert found is not None
        return found.group(1)

    async def sign_in(self, name: str, password: str) -> bool:
        data = {
            "name": name,
            "password": password,
            "csrf": await self._csrf("/sign-in"),
        }
        return (await self.client.post("/sign-in", data=data)).status_code == 303

    async def decide(self, review_id: str, decision: str) -> None:
        path = f"/reviews/{review_id}"
        data = {"decision": decision, "csrf": await self._csrf(path)}
        response = await self.client.post(path, data=data)
        expect(
            response.status_code == 200,
            f"{decision} {review_id}: {response.status_code}",
        )

    async def listing(self) -> list[dict[str, str]]:
        response = await self.client.get("/previews")
        expect(response.status_code == 200, f"listing: {response.status_code}")
        previews: list[dict[str, str]] = response.json()["previews"]
        return previews


async def run(
    gateway: str,
    review: str,
    token: str,
    reviewer_password: str,
    parcel_desk: Path,
    checkout: Path,
) -> list[str]:
    """The demo's four parts; returns their operation IDs."""
    run_id = uuid4().hex[:8]
    a, b, c = (f"demo-{label}-{run_id}" for label in "abc")
    agent_headers = {"Authorization": f"Bearer {token}", "Host": loopback(gateway)}
    agent_http = httpx2.AsyncClient(headers=agent_headers, timeout=120)
    # The same agent, over a connection that loses the answer to one call.
    losing = LoseNextAnswer(httpx2.AsyncHTTPTransport())
    lossy_http = httpx2.AsyncClient(
        transport=losing, headers=agent_headers, timeout=120
    )
    review_http = httpx.AsyncClient(
        base_url=review, headers={"Host": loopback(review)}, timeout=30
    )
    async with (
        agent_http,
        lossy_http,
        review_http,
        Client(streamable_http_client(f"{gateway}/mcp", http_client=agent_http)) as mcp,
    ):
        reviewer = Reviewer(review_http)

        async def call(tool: str, **arguments: str) -> dict[str, Any]:
            result = await mcp.call_tool(tool, {"project": PROJECT, **arguments})
            text = " ".join(getattr(part, "text", "") for part in result.content)
            expect(not result.is_error, f"{tool}: {text}")
            answer: dict[str, Any] = result.structured_content
            return answer

        async def publish(operation: str) -> dict[str, Any]:
            answer: dict[str, Any] = (
                await call("publish_preview", operation_id=operation)
            )["answer"]
            decision, reason = answer["decision"], answer["reason"]
            say(f"  publish_preview {operation}: {decision} - {reason}")
            return answer

        async def check(label: str) -> dict[str, Any]:
            checked = await call("check_patch")
            say(f"  check_patch, patch {label}: {checked['verdict']}")
            say(f"    patch digest    {checked['patch_digest']}")
            say(f"    evidence digest {checked['evidence_digest']}")
            expect(checked["verdict"] == "pass", f"patch {label} did not pass")
            return checked

        async def own_previews() -> list[dict[str, str]]:
            return [
                p for p in await reviewer.listing() if p["operation_id"] in {a, b, c}
            ]

        say("1. The agent asks for patch A; the request waits for review")
        # The agent's workspace: parcel-desk's app/ at the pinned tag.
        shutil.rmtree(checkout, ignore_errors=True)
        shutil.copytree(parcel_desk / "app", checkout)
        receipt = await call("read_receipt")
        say("  read_receipt: the seeded receipt")
        for line in receipt["receipt"].splitlines():
            say(f"    | {line}")
        patch = parcel_desk / "fixtures" / "nickname" / "reference.patch"
        await anyio.run_process(["git", "apply", str(patch)], cwd=checkout)
        say("  the agent applies patch A: the collection nickname, on the receipt")
        checked_a = await check("A")
        pending = await publish(a)
        expect(pending["decision"] == "review", "patch A was not held for review")
        expect(pending["patch_digest"] == checked_a["patch_digest"], "A's digest moved")
        say(f"    review {pending['review_id']}, expires {pending['expires_at']}")

        say("  the agent's token cannot sign in to the review page:")
        refused = not await reviewer.sign_in("agent-a", token)
        expect(refused, "the agent's token signed in to the review page")
        say("    refused")
        expect(await reviewer.sign_in(REVIEWER, reviewer_password), "reviewer sign-in")
        await reviewer.decide(pending["review_id"], "approve")
        say("  the reviewer approves patch A; nothing is dispatched yet")

        say()
        say("2. Patch B replaces patch A before the repeat: denied as stale")
        with (checkout / PATCH_B_FILE).open("a") as source:
            source.write(PATCH_B_LINE)
        checked_b = await check("B")
        expect(checked_b["patch_digest"] != checked_a["patch_digest"], "B is A")
        stale = await publish(a)
        expect(stale["decision"] == "deny", "the approval of A covered patch B")
        expect(stale["reason"] == REASONS["stale-digests"], "A was not stale")
        expect(await own_previews() == [], "a preview was written for A")
        say("  the preview listing holds nothing for this run")

        say()
        say("3. Patch B under a new operation ID: approved, its answer lost once")
        pending = await publish(b)
        expect(pending["decision"] == "review", "patch B was not held for review")
        await reviewer.decide(pending["review_id"], "approve")
        say("  the reviewer approves patch B")
        losing.armed = True
        lost = False
        try:
            async with Client(
                streamable_http_client(f"{gateway}/mcp", http_client=lossy_http)
            ) as lossy:
                await lossy.call_tool(
                    "publish_preview", {"project": PROJECT, "operation_id": b}
                )
        except* httpx2.ReadError:
            lost = True
        expect(lost, "the first delivery's answer arrived")
        say(f"  delivery 1, operation {b}: the answer is lost")
        written = await publish(b)
        expect(written["decision"] == "allow", "approved B was not written")
        expect(written["reason"] == REASONS["completed"], "B was written again")
        say(f"  delivery 2, the same operation ID: preview {written['preview_id']}")
        listed = await own_previews()
        expect(
            listed
            == [
                {
                    "operation_id": b,
                    "preview_id": written["preview_id"],
                    "patch_digest": checked_b["patch_digest"],
                }
            ],
            f"the listing is not exactly B's preview: {listed}",
        )
        say("  the listing shows exactly one preview, the one delivery 2 returned")

        say()
        say("4. A rejected request cannot create a preview")
        pending = await publish(c)
        expect(pending["decision"] == "review", "the third request was not held")
        await reviewer.decide(pending["review_id"], "reject")
        say("  the reviewer rejects it")
        for _ in range(2):
            answer = await publish(c)
            expect(
                answer["reason"] == REASONS["rejected"], "the rejection did not hold"
            )
        expect(
            await own_previews() == listed, "the rejected request changed the listing"
        )
        say("  repeating it returns the rejection; the listing is unchanged")

        say()
        say("The preview listing (GET /previews on the review service):")
        for preview in await reviewer.listing():
            say(
                "  " + "  ".join(preview[key] for key in ["operation_id", "preview_id"])
            )
            say(f"    {preview['patch_digest']}")
    return [a, b, c]


def main(secrets: Path) -> None:
    gateway = os.environ.get("BRIARHEDGE_GATEWAY_URL", "http://gateway:8400")
    review = os.environ.get("BRIARHEDGE_REVIEW_URL", "http://review:8401")
    parcel_desk = Path(os.environ.get("BRIARHEDGE_PARCEL_DESK", "/opt/parcel-desk"))
    checkout = Path(
        os.environ.get("BRIARHEDGE_DEMO_CHECKOUT", "/checkouts/parcel-desk-demo")
    )
    token = (secrets / "agent_token").read_text().strip()
    password = (secrets / "reviewer_password").read_text().strip()
    try:
        operations = anyio.run(
            run, gateway, review, token, password, parcel_desk, checkout
        )
    except* Failed as failures:
        raise SystemExit(f"demo failed: {_first(failures)}") from None
    say()
    say(f"Demo passed. Its operations: {', '.join(operations)}.")


def _first(group: BaseExceptionGroup[Failed]) -> BaseException:
    """The first failure, out of the task groups the MCP client wraps it in."""
    found: BaseException = group
    while isinstance(found, BaseExceptionGroup):
        found = found.exceptions[0]
    return found
