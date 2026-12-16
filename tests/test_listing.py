"""The review service publishes the read-only preview listing as
preview_listing/v1, from committed rows only, and the gateway's MCP endpoint
neither returns nor links to it."""

import json
from pathlib import Path
from typing import Any

import httpx
import jsonschema  # type: ignore[import-untyped]
import pytest
from conftest import (
    PARCEL_DESK,
    Connections,
    as_role,
    call,
    configuration,
    http,
    mcp_client,
    pending_review,
    serving,
    token,
)
from sqlalchemy import Connection, create_engine, text

SCHEMA = json.loads(
    (
        PARCEL_DESK / "contract" / "messages" / "preview_listing" / "v1" / "schema.json"
    ).read_text()
)

pytestmark = pytest.mark.anyio


async def listed(site: httpx.AsyncClient) -> list[dict[str, str]]:
    """The listing's previews, after checking it against the pinned schema."""
    response = await site.get("/previews")
    assert response.status_code == 200
    listing = response.json()
    jsonschema.validate(listing, SCHEMA)
    assert listing["message"] == "preview_listing/v1"
    previews: list[dict[str, str]] = listing["previews"]
    return previews


def approve(database: Connection, review_id: str) -> Any:
    with as_role(database, "briarhedge_review"):
        return database.scalar(
            text(
                "INSERT INTO approvals (review_id, reviewer, approved)"
                " VALUES (:review_id, 'reviewer', true) RETURNING approval_id"
            ),
            {"review_id": review_id},
        )


async def test_an_empty_listing_is_valid(site: httpx.AsyncClient) -> None:
    assert await listed(site) == []


async def test_the_listing_shows_each_preview_the_gateway_wrote(
    site: httpx.AsyncClient,
    connections: Connections,
    database: Connection,
    tmp_path: Path,
    uv_cache: str,
) -> None:
    written = []
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        for principal, operation in [("agent-a", "op-a"), ("agent-b", "op-b")]:
            publish = {"operation_id": operation}
            opened = await call(
                app, principal, "publish_preview", "parcel-desk", **publish
            )
            approve(database, opened.structured_content["answer"]["review_id"])
            result = await call(
                app, principal, "publish_preview", "parcel-desk", **publish
            )
            answer = result.structured_content["answer"]
            assert answer["decision"] == "allow"
            written.append(
                {
                    "operation_id": operation,
                    "preview_id": answer["preview_id"],
                    "patch_digest": answer["patch_digest"],
                }
            )
        # A review still pending has no preview.
        await call(
            app, "agent-a", "publish_preview", "parcel-desk", operation_id="op-c"
        )

    # No sign-in: the listing grants nothing.
    assert await listed(site) == written


async def test_nothing_uncommitted_is_listed(
    site: httpx.AsyncClient, database: Connection, database_url: str
) -> None:
    review_id = pending_review(database)
    approval_id = approve(database, review_id)
    digest = database.scalar(text("SELECT patch_digest FROM operations"))
    engine = create_engine(database_url)
    try:
        with engine.connect() as writer:
            writer.execute(
                text(
                    "INSERT INTO previews (operation_id, approval_id, patch_digest)"
                    " VALUES ('op-0001', :approval_id, :digest)"
                ),
                {"approval_id": approval_id, "digest": digest},
            )
            assert await listed(site) == []
            writer.commit()
    finally:
        engine.dispose()

    assert [preview["operation_id"] for preview in await listed(site)] == ["op-0001"]


async def test_no_mcp_tool_returns_or_links_to_the_listing(
    connections: Connections, tmp_path: Path, uv_cache: str
) -> None:
    async with serving(configuration(tmp_path, uv_cache), connections) as app:
        async with mcp_client(app, "agent-a") as mcp:
            tools = (await mcp.list_tools()).tools
        authorised = {"Authorization": f"Bearer {token('agent-a')}"}
        async with http(app, **authorised) as client:
            gateway_listing = await client.get("/previews")

    described = json.dumps([tool.model_dump(mode="json") for tool in tools]).lower()
    assert "/previews" not in described
    assert "listing" not in described
    assert gateway_listing.status_code == 404
