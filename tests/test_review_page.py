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
    assert diff.locator("*").count() == 0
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
