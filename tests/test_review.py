"""The review service lets only the reviewer in, with a strict cookie and a CSRF
token on every form; refuses non-loopback Host and Origin; sends a Content
Security Policy without scripts on every response; escapes the diff; and
records an approval, dispatching nothing."""

import re
from typing import Any

import httpx
import pytest
from conftest import REVIEWER_PASSWORD, SITE, pending_review, token
from sqlalchemy import Connection, text

from briarhedge import review

HOSTILE = 'diff --git a/x b/x\n+<script>alert("agent")</script><b>bold</b>\n'

pytestmark = pytest.mark.anyio


def csrf(page: httpx.Response) -> str:
    found = re.search(r'name="csrf" value="([^"]+)"', page.text)
    assert found is not None, page.text
    return found.group(1)


async def sign_in(
    site: httpx.AsyncClient, name: str = "reviewer", password: str = REVIEWER_PASSWORD
) -> httpx.Response:
    form = await site.get("/sign-in")
    data = {"name": name, "password": password, "csrf": csrf(form)}
    return await site.post("/sign-in", data=data)


async def decide(
    site: httpx.AsyncClient, review_id: str, decision: str = "approve", **headers: str
) -> httpx.Response:
    page = await site.get(f"/reviews/{review_id}")
    data = {"decision": decision, "csrf": csrf(page)}
    return await site.post(f"/reviews/{review_id}", data=data, headers=headers)


def approvals(database: Connection) -> list[dict[str, Any]]:
    rows = database.execute(text("TABLE approvals ORDER BY decided_at"))
    return [dict(row._mapping) for row in rows]


async def test_the_reviewer_signs_in_with_an_httponly_strict_cookie(
    site: httpx.AsyncClient,
) -> None:
    signed_in = await sign_in(site)

    assert (signed_in.status_code, signed_in.headers["location"]) == (303, "/")
    cookie = signed_in.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    listing = await site.get("/")
    assert listing.status_code == 200
    assert "Signed in as reviewer" in listing.text


@pytest.mark.parametrize(
    ("name", "password"),
    [
        ("reviewer", "wrong"),
        ("reviewer", token("agent-a")),
        ("agent-a", REVIEWER_PASSWORD),
        ("agent-a", token("agent-a")),
    ],
    ids=["wrong password", "agent token", "agent name", "agent credentials"],
)
async def test_anything_but_the_reviewers_password_is_refused(
    site: httpx.AsyncClient, name: str, password: str
) -> None:
    refused = await sign_in(site, name, password)

    assert refused.status_code == 401
    assert "Sign-in failed." in refused.text
    listing = await site.get("/")
    assert (listing.status_code, listing.headers["location"]) == (303, "/sign-in")


async def test_signed_out_pages_send_the_visitor_to_sign_in(
    site: httpx.AsyncClient, database: Connection
) -> None:
    review_id = pending_review(database)

    shown = await site.get(f"/reviews/{review_id}")
    posted = await site.post(f"/reviews/{review_id}", data={"decision": "approve"})

    assert (shown.status_code, shown.headers["location"]) == (303, "/sign-in")
    assert posted.status_code == 403
    assert approvals(database) == []


async def test_every_form_needs_the_sessions_csrf_token(
    site: httpx.AsyncClient, database: Connection
) -> None:
    review_id = pending_review(database)
    await site.get("/sign-in")
    missing = await site.post(
        "/sign-in", data={"name": "reviewer", "password": REVIEWER_PASSWORD}
    )
    await sign_in(site)
    wrong = {"decision": "approve", "csrf": "not-the-token"}
    forged = await site.post(f"/reviews/{review_id}", data=wrong)
    signed_out = await site.post("/sign-out", data={"csrf": "not-the-token"})

    assert [missing.status_code, forged.status_code, signed_out.status_code] == [
        403,
        403,
        403,
    ]
    assert approvals(database) == []


async def test_a_non_loopback_host_or_origin_is_refused(
    site: httpx.AsyncClient, database: Connection
) -> None:
    review_id = pending_review(database)
    await sign_in(site)

    rebound = await site.get("/sign-in", headers={"Host": "evil.example"})
    foreign = await decide(site, review_id, Origin="http://evil.example")
    same_site = await decide(site, review_id, Origin=SITE)

    assert (rebound.status_code, foreign.status_code) == (400, 403)
    assert same_site.status_code == 200
    assert len(approvals(database)) == 1


async def test_every_response_carries_a_policy_without_scripts(
    site: httpx.AsyncClient,
) -> None:
    responses = [
        await site.get("/sign-in"),
        await site.get("/"),
        await site.get("/health"),
        await site.get("/sign-in", headers={"Host": "evil.example"}),
        await site.get("/sign-in", headers={"Origin": "http://evil.example"}),
        await site.post("/sign-out"),
    ]
    await sign_in(site)
    responses.append(await site.get("/reviews/00000000-0000-0000-0000-000000000000"))

    assert [response.status_code for response in responses] == [
        200,
        303,
        200,
        400,
        403,
        403,
        404,
    ]
    for response in responses:
        policy = response.headers["content-security-policy"]
        assert "script-src 'none'" in policy
        assert "default-src 'none'" in policy


async def test_the_review_page_shows_what_is_approved_and_escapes_the_diff(
    site: httpx.AsyncClient, database: Connection
) -> None:
    review_id = pending_review(database, HOSTILE)
    await sign_in(site)

    page = (await site.get(f"/reviews/{review_id}")).text

    digest = database.scalar(text("SELECT patch_digest FROM action_records"))
    for shown in [digest, "sha256:" + "e" * 64, "show-nickname: pass", "op-0001"]:
        assert shown in page
    assert "Expires</dt><dd>" in page
    assert "&lt;script&gt;alert(&#34;agent&#34;)&lt;/script&gt;&lt;b&gt;" in page
    assert "<script>" not in page
    assert "<b>" not in page


async def test_approving_records_the_reviewer_and_time_and_dispatches_nothing(
    site: httpx.AsyncClient, database: Connection
) -> None:
    approve = pending_review(database, operation_id="op-approve")
    reject = pending_review(database, operation_id="op-reject")
    await sign_in(site)

    approved = await decide(site, approve)
    rejected = await decide(site, reject, "reject")
    again = await decide(site, approve, "reject")

    assert (approved.status_code, rejected.status_code) == (200, 200)
    assert again.status_code == 409
    recorded = {
        (str(row["review_id"]), row["reviewer"], row["approved"])
        for row in approvals(database)
    }
    assert recorded == {(approve, "reviewer", True), (reject, "reviewer", False)}
    assert all(row["decided_at"] is not None for row in approvals(database))
    # Nothing is dispatched: no preview, every operation still open.
    assert database.scalar(text("SELECT count(*) FROM previews")) == 0
    assert database.scalar(
        text("SELECT array_agg(DISTINCT state) FROM operations")
    ) == ["open"]
    assert (await site.get("/")).text.count("/reviews/") == 0


@pytest.mark.parametrize("state", ["expired", "closed"])
async def test_a_review_that_is_not_open_records_nothing(
    site: httpx.AsyncClient, database: Connection, state: str
) -> None:
    if state == "expired":
        review_id = pending_review(database, requested="2 hours", expires="1 hour")
    else:
        review_id = pending_review(database)
        database.execute(text("UPDATE review_requests SET closed_at = now()"))
    await sign_in(site)

    page = await site.get(f"/reviews/{review_id}")
    forced = await site.post(
        f"/reviews/{review_id}", data={"decision": "approve", "csrf": csrf(page)}
    )

    assert "Approve</button>" not in page.text
    assert forced.status_code == 409
    assert approvals(database) == []


async def test_the_review_service_acts_as_its_own_role(database_url: str) -> None:
    engine = review.database(database_url)
    async with engine.connect() as connection:
        role = await connection.scalar(text("SELECT current_user"))
    await engine.dispose()

    assert role == "briarhedge_review"


def test_a_password_checks_only_against_its_own_hash() -> None:
    hashed = review.scrypt_hash("secret", n=2**14)

    assert review.verify("secret", hashed)
    assert not review.verify("Secret", hashed)
    assert hashed != review.scrypt_hash("secret", n=2**14)


# Characters that reorder text (direction controls) or hide it (zero-width,
# invisible and blank-looking characters, and controls), each shown as a marker.
HIDDEN = [
    *"\u061c\u200b\u200c\u200d\u200e\u200f\u2028\u2029",
    *"\u202a\u202b\u202c\u202d\u202e\u2060\u2066\u2067\u2068\u2069",
    *"\u00ad\u034f\u115f\u1160\u17b4\u180b\u3164\ufe0f\uffa0\ufeff",
    *"\u00a0\u3000\r\x00\x1b\x7f\x85",
    "\U000e0041",
    "\U000e0100",
]
SHOWN = [*"a ~\t\n\u00e9\u0436\u4e2d\u05d0\u0627", "\U0001f600"]


@pytest.mark.parametrize("character", HIDDEN, ids=[f"U+{ord(c):04X}" for c in HIDDEN])
def test_a_character_that_reorders_or_hides_text_becomes_a_marker(
    character: str,
) -> None:
    marker = f"&lt;U+{ord(character):04X}&gt;"
    assert review.marked(f"a{character}b") == f"a<mark>{marker}</mark>b"


def test_every_other_character_is_shown_as_itself_and_escaped() -> None:
    text = "".join(SHOWN) + '<b class="x">&amp;'
    escaped = "&lt;b class=&#34;x&#34;&gt;&amp;amp;"

    assert review.marked(text) == "".join(SHOWN) + escaped


def test_characters_outside_ascii_drawn_as_themselves_are_counted() -> None:
    # A Cyrillic е (U+0435) draws exactly as a Latin e.
    assert review.non_ascii('if user.role == "gu\u0435st":') == 1
    assert review.non_ascii("".join(SHOWN)) == 6
    assert review.non_ascii("plain ASCII,\tand a newline\n") == 0
    # Characters already shown as markers are counted apart.
    assert review.non_ascii("\u202e\u200b\u00a0") == 0
