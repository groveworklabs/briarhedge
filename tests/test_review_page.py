"""In a real browser, the reviewer signs in, approves one review and rejects
another, and a diff full of HTML stays text: no element, no script."""

import threading
import time
from collections.abc import Iterator

import pytest
import uvicorn
from conftest import REVIEWER_PASSWORD, pending_review
from playwright.sync_api import Dialog, Page, expect, sync_playwright
from sqlalchemy import Connection, text

from briarhedge import review
from briarhedge.config import Config

HOSTILE = (
    "diff --git a/receipt b/receipt\n"
    '+<script>alert("agent")</script><b>bold</b><img src=x onerror=alert(1)>\n'
)
# A homoglyph: the "е" is Cyrillic (U+0435), so the string is not "guest".
LOOKALIKE = 'diff --git a/roles.py b/roles.py\n+    if user.role == "gu\u0435st":\n'
# Trojan Source: drawn as is, this line reads `if access != "user": # admin
# only`, but the string compared is not "user".
TROJAN = (
    "diff --git a/access.py b/access.py\n"
    '+    if access != "user\u202e \u2066# admin only\u2069 \u2066":\n'
)


@pytest.fixture
def page() -> Iterator[Page]:
    """A page in headless Chromium. Playwright starts and stops with each test,
    because its event loop would stop the AnyIO tests that follow."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield browser.new_page()
        finally:
            browser.close()


@pytest.fixture
def served(
    reviewer_config: Config, database: Connection, database_url: str
) -> Iterator[str]:
    """The review service on a free loopback port, in its own thread."""
    app = review.app(reviewer_config, review.database(database_url))
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning")
    )
    thread = threading.Thread(target=server.run)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "the review service did not start"
        time.sleep(0.05)
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(10)


def test_the_reviewer_approves_and_rejects_and_a_hostile_diff_stays_text(
    page: Page, served: str, database: Connection
) -> None:
    approve = pending_review(database, HOSTILE, operation_id="op-approve")
    reject = pending_review(database, operation_id="op-reject")
    dialogs: list[str] = []

    def dismissed(dialog: Dialog) -> None:
        dialogs.append(dialog.message)
        dialog.dismiss()

    page.on("dialog", dismissed)

    page.goto(f"{served}/")
    page.get_by_label("Name").fill("reviewer")
    page.get_by_label("Password").fill(REVIEWER_PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Pending reviews")).to_be_visible()

    page.get_by_role("link", name=approve).click()
    diff = page.locator("#diff")
    assert diff.text_content() == HOSTILE
    # No element but the one that keeps the text in the order it is stored.
    assert diff.locator("*").count() == diff.locator("bdo[dir=ltr]").count() == 1
    expect(page.locator("#hidden-characters")).to_have_count(0)
    page.get_by_role("button", name="Approve").click()
    expect(page.get_by_role("heading", name="Approved")).to_be_visible()

    page.goto(f"{served}/reviews/{reject}")
    page.get_by_role("button", name="Reject").click()
    expect(page.get_by_role("heading", name="Rejected")).to_be_visible()

    page.goto(f"{served}/reviews/{approve}")
    expect(page.locator("#decision")).to_contain_text("Approved by reviewer")
    assert dialogs == []
    rows = database.execute(text("SELECT review_id, reviewer, approved FROM approvals"))
    assert {(str(row.review_id), row.reviewer, row.approved) for row in rows} == {
        (approve, "reviewer", True),
        (reject, "reviewer", False),
    }
    assert database.scalar(text("SELECT count(*) FROM previews")) == 0


def test_characters_that_reorder_or_hide_text_are_marked_under_a_warning(
    page: Page, served: str, database: Connection
) -> None:
    trojan = pending_review(database, TROJAN, test_summary="show-nickname: pass\u200b")

    page.goto(f"{served}/")
    page.get_by_label("Name").fill("reviewer")
    page.get_by_label("Password").fill(REVIEWER_PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    page.goto(f"{served}/reviews/{trojan}")

    diff = page.locator("#diff")
    assert diff.text_content() == (
        "diff --git a/access.py b/access.py\n"
        '+    if access != "user<U+202E> <U+2066># admin only<U+2069> <U+2066>":\n'
    )
    assert diff.locator("mark").all_text_contents() == [
        "<U+202E>",
        "<U+2066>",
        "<U+2069>",
        "<U+2066>",
    ]
    summary = page.locator("#test-summary")
    assert summary.text_content() == "show-nickname: pass<U+200B>"
    assert summary.locator("mark").all_text_contents() == ["<U+200B>"]
    warning = page.locator("#hidden-characters")
    expect(warning).to_contain_text("5 characters that can reorder or hide text")
    warning_box, diff_box = warning.bounding_box(), diff.bounding_box()
    assert warning_box is not None and diff_box is not None
    assert warning_box["y"] < diff_box["y"]


def test_characters_outside_ascii_are_drawn_as_themselves_under_a_warning(
    page: Page, served: str, database: Connection
) -> None:
    lookalike = pending_review(database, LOOKALIKE)

    page.goto(f"{served}/")
    page.get_by_label("Name").fill("reviewer")
    page.get_by_label("Password").fill(REVIEWER_PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    page.goto(f"{served}/reviews/{lookalike}")

    diff = page.locator("#diff")
    assert diff.text_content() == LOOKALIKE
    assert diff.locator("mark").count() == 0
    warning = page.locator("#hidden-characters")
    expect(warning).to_contain_text("1 character outside ASCII")
    expect(warning).not_to_contain_text("reorder or hide text")
    warning_box, diff_box = warning.bounding_box(), diff.bounding_box()
    assert warning_box is not None and diff_box is not None
    assert warning_box["y"] < diff_box["y"]
