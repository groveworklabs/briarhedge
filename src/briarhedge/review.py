"""The review service: a reviewer signs in, sees each pending review's stored
diff, digests, test summary and expiry, and approves or rejects it. Approving
records consent and dispatches nothing: the agent repeats its call, and the
gateway checks everything again (docs/PRODUCT.md).

It shares nothing with the gateway (AGENTS.md invariant 7): its own process and
port, the reviewer's password alone, checked with hashlib.scrypt off the event
loop, and the database role briarhedge_review on every connection, which may
insert approvals and read only what a reviewer needs.

It also serves the read-only preview listing, GET /previews, as
preview_listing/v1 from committed rows: each preview's operation ID, preview ID
and patch digest, the only columns its role may read. The listing grants
nothing, so it needs no sign-in, and no MCP tool returns or links to it.

The diff is text the agent wrote, so every response carries a Content Security
Policy with script-src 'none', and the templates escape everything. The diff and
the test summary are drawn in the order they are stored, and each character that
could reorder or hide text is shown as its code point under a warning (marked),
so the reviewer reads the characters the approval binds; a second warning
counts the other characters outside ASCII, which may look like others. Every
request must name a loopback Host, and a loopback Origin when it names one. The
session cookie is signed, HttpOnly and SameSite=Strict, and every form carries
the session's CSRF token.
"""

import hashlib
import hmac
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import anyio
from fastapi import FastAPI, Form, Request
from fastapi.responses import (
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup, escape
from sqlalchemy import URL, func, literal, select
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from briarhedge.config import Config
from briarhedge.tables import (
    action_records,
    approvals,
    previews,
    review_requests,
    stored_copies,
)

ROLE = "briarhedge_review"
LOOPBACK_HOSTS = ["127.0.0.1", "localhost"]
LOOPBACK_ORIGIN = re.compile(r"http://(127\.0\.0\.1|localhost)(:[0-9]+)?")
POLICY = (
    "default-src 'none'; script-src 'none'; style-src 'self'; form-action 'self'; "
    "frame-ancestors 'none'; base-uri 'none'"
)
HEADERS = [
    (b"content-security-policy", POLICY.encode()),
    (b"x-content-type-options", b"nosniff"),
    # Not no-referrer, under which browsers send "Origin: null" with a form.
    (b"referrer-policy", b"same-origin"),
    (b"cache-control", b"no-store"),
]
SESSION_SECONDS = 3600
# Each review, with the action record it reviews and its approval, if any.
REVIEWS = review_requests.join(
    action_records,
    action_records.c.action_record_id == review_requests.c.action_record_id,
).outerjoin(approvals, approvals.c.review_id == review_requests.c.review_id)
SHOWN = [
    review_requests.c.review_id,
    review_requests.c.requested_at,
    review_requests.c.expires_at,
    action_records.c.operation_id,
    action_records.c.principal,
    action_records.c.project,
    action_records.c.environment,
    action_records.c.patch_digest,
]


def scrypt_hash(password: str, n: int = 2**17, r: int = 8, p: int = 1) -> str:
    """A hash for configuration: scrypt:<n>:<r>:<p>$<salt hex>$<hash hex>."""
    salt = secrets.token_bytes(16)
    derived = _scrypt(password, salt, n, r, p, 32)
    return f"scrypt:{n}:{r}:{p}${salt.hex()}${derived.hex()}"


def verify(password: str, stored: str) -> bool:
    parameters, salt, expected = stored.split("$")
    n, r, p = (int(value) for value in parameters.split(":")[1:])
    derived = _scrypt(password, bytes.fromhex(salt), n, r, p, len(expected) // 2)
    return hmac.compare_digest(derived, bytes.fromhex(expected))


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int, length: int) -> bytes:
    memory = 2 * 128 * n * r * p
    return hashlib.scrypt(
        password.encode(), salt=salt, n=n, r=r, p=p, maxmem=memory, dklen=length
    )


# Letters and marks that draw as nothing although Python counts them printable:
# the default-ignorable ones (Unicode's DerivedCoreProperties) outside Cf and Cn.
INVISIBLE = {
    *"\u034f\u115f\u1160\u17b4\u17b5\u180b\u180c\u180d\u180f\u3164\uffa0",
    *map(chr, range(0xFE00, 0xFE10)),
    *map(chr, range(0xE0100, 0xE01F0)),
}
# Everything but tab, newline and printable ASCII, to look at one by one.
UNUSUAL = re.compile(r"[^\t\n -~]")


def _hides(character: str) -> bool:
    """Whether a character can reorder or hide text: a control, a format
    character such as a direction control or a zero-width one, a line or
    paragraph separator, a space other than ASCII's, a private or unassigned
    code point, or an invisible letter or mark."""
    return not character.isprintable() or character in INVISIBLE


def marked(text: str) -> Markup:
    """The text, escaped, with each character that can reorder or hide text
    shown as its highlighted code point, such as <U+202E>."""

    def marker(found: re.Match[str]) -> str:
        character = found[0]
        if not _hides(character):
            return character
        return f"<mark>&lt;U+{ord(character):04X}&gt;</mark>"

    return Markup(UNUSUAL.sub(marker, str(escape(text))))


def hidden(text: str) -> int:
    """How many characters in the text can reorder or hide it."""
    return sum(map(_hides, UNUSUAL.findall(text)))


def non_ascii(text: str) -> int:
    """How many characters outside ASCII the text draws as themselves: a letter
    from another alphabet can look exactly like a Latin one."""
    return sum(not _hides(character) for character in UNUSUAL.findall(text))


def _utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def database(url: str | URL) -> AsyncEngine:
    """An engine that acts as the review service's role on every connection, and
    checks a pooled connection before use, so a restarted PostgreSQL costs no
    request."""
    return create_async_engine(
        url, pool_pre_ping=True, connect_args={"options": f"-c role={ROLE}"}
    )


class Guard:
    """Adds the security headers to every response, and refuses a request whose
    Origin is not loopback."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secured(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *HEADERS]
            await send(message)

        origin = dict(scope["headers"]).get(b"origin")
        if origin is not None and not LOOPBACK_ORIGIN.fullmatch(origin.decode()):
            refused = PlainTextResponse("Origin not allowed\n", status_code=403)
            await refused(scope, receive, secured)
            return
        await self.app(scope, receive, secured)


def app(config: Config, engine: AsyncEngine) -> FastAPI:
    environment = Environment(
        loader=FileSystemLoader(Path(__file__).with_name("templates")),
        autoescape=True,
    )
    environment.filters["utc"] = _utc
    environment.filters["marked"] = marked
    environment.filters["hidden"] = hidden
    environment.filters["non_ascii"] = non_ascii
    pages = Jinja2Templates(env=environment)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    review = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    review.add_middleware(
        SessionMiddleware,
        secret_key=secrets.token_urlsafe(32),
        session_cookie="briarhedge_review",
        max_age=SESSION_SECONDS,
        same_site="strict",
    )
    review.add_middleware(TrustedHostMiddleware, allowed_hosts=LOOPBACK_HOSTS)
    review.add_middleware(Guard)

    def page(
        request: Request, name: str, status: int = 200, **context: Any
    ) -> Response:
        token = request.session.setdefault("csrf", secrets.token_urlsafe(32))
        context |= {"csrf": token, "reviewer": request.session.get("reviewer")}
        return pages.TemplateResponse(request, name, context, status_code=status)

    def forged(request: Request, csrf: str) -> bool:
        expected = request.session.get("csrf")
        return expected is None or not hmac.compare_digest(expected, csrf)

    @review.get("/health")
    async def health() -> PlainTextResponse:
        return PlainTextResponse("ok\n")

    @review.get("/previews")
    async def listing() -> JSONResponse:
        query = select(
            previews.c.operation_id, previews.c.preview_id, previews.c.patch_digest
        ).order_by(previews.c.operation_id, previews.c.preview_id)
        async with engine.connect() as connection:
            written = (await connection.execute(query)).all()
        return JSONResponse(
            {
                "message": "preview_listing/v1",
                "previews": [
                    {
                        "operation_id": row.operation_id,
                        "preview_id": str(row.preview_id),
                        "patch_digest": row.patch_digest,
                    }
                    for row in written
                ],
            }
        )

    @review.get("/sign-in")
    async def sign_in_form(request: Request) -> Response:
        return page(request, "sign_in.html")

    @review.post("/sign-in")
    async def sign_in(
        request: Request,
        name: str = Form(""),
        password: str = Form(""),
        csrf: str = Form(""),
    ) -> Response:
        if forged(request, csrf):
            return PlainTextResponse("Missing or wrong CSRF token\n", status_code=403)
        reviewer = config.reviewer
        right = await anyio.to_thread.run_sync(
            verify, password, reviewer.password_scrypt
        )
        if not (right and hmac.compare_digest(name, reviewer.name)):
            return page(request, "sign_in.html", 401, failed=True)
        request.session.clear()
        request.session.update(reviewer=reviewer.name, csrf=secrets.token_urlsafe(32))
        return RedirectResponse("/", status_code=303)

    @review.post("/sign-out")
    async def sign_out(request: Request, csrf: str = Form("")) -> Response:
        if forged(request, csrf):
            return PlainTextResponse("Missing or wrong CSRF token\n", status_code=403)
        request.session.clear()
        return RedirectResponse("/sign-in", status_code=303)

    @review.get("/")
    async def pending(request: Request) -> Response:
        if "reviewer" not in request.session:
            return RedirectResponse("/sign-in", status_code=303)
        query = (
            select(*SHOWN)
            .select_from(REVIEWS)
            .where(
                review_requests.c.closed_at.is_(None),
                approvals.c.approval_id.is_(None),
                review_requests.c.expires_at > func.clock_timestamp(),
            )
            .order_by(review_requests.c.requested_at)
        )
        async with engine.connect() as connection:
            reviews = (await connection.execute(query)).all()
        return page(request, "reviews.html", reviews=reviews)

    @review.get("/reviews/{review_id}")
    async def show(request: Request, review_id: UUID) -> Response:
        if "reviewer" not in request.session:
            return RedirectResponse("/sign-in", status_code=303)
        query = (
            select(
                *SHOWN,
                review_requests.c.policy_revision,
                review_requests.c.closed_at,
                action_records.c.evidence_digest,
                stored_copies.c.patch,
                stored_copies.c.test_summary,
                approvals.c.approved,
                approvals.c.reviewer.label("decided_by"),
                approvals.c.decided_at,
                (review_requests.c.expires_at <= func.clock_timestamp()).label(
                    "expired"
                ),
            )
            .select_from(
                REVIEWS.join(
                    stored_copies,
                    stored_copies.c.action_record_id
                    == action_records.c.action_record_id,
                )
            )
            .where(review_requests.c.review_id == review_id)
        )
        async with engine.connect() as connection:
            found = (await connection.execute(query)).first()
        if found is None:
            return page(request, "missing.html", 404)
        return page(request, "review.html", review=found)

    @review.post("/reviews/{review_id}")
    async def decide(
        request: Request,
        review_id: UUID,
        decision: str = Form(""),
        csrf: str = Form(""),
    ) -> Response:
        reviewer = request.session.get("reviewer")
        if reviewer is None or forged(request, csrf):
            return PlainTextResponse("Missing or wrong CSRF token\n", status_code=403)
        if decision not in {"approve", "reject"}:
            return PlainTextResponse("Approve or reject\n", status_code=400)
        # Recorded only while the review is open, unexpired and undecided.
        open_review = select(
            review_requests.c.review_id,
            literal(reviewer),
            literal(decision == "approve"),
        ).where(
            review_requests.c.review_id == review_id,
            review_requests.c.closed_at.is_(None),
            review_requests.c.expires_at > func.clock_timestamp(),
        )
        statement = (
            upsert(approvals)
            .from_select(["review_id", "reviewer", "approved"], open_review)
            .on_conflict_do_nothing()
            .returning(approvals.c.approval_id)
        )
        async with engine.begin() as connection:
            recorded = await connection.scalar(statement)
        if recorded is None:
            return page(request, "closed.html", 409)
        return page(request, "decided.html", approved=decision == "approve")

    return review
