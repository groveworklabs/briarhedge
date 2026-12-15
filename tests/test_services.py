"""The tests reach PostgreSQL 18 and OPA from the Compose test profile."""

import os
import urllib.request

from sqlalchemy import create_engine, text

OPA_URL = "http://127.0.0.1:58181"


def test_postgresql_18_answers() -> None:
    engine = create_engine(os.environ["BRIARHEDGE_DATABASE_URL"])
    try:
        with engine.connect() as connection:
            version = connection.execute(text("SHOW server_version_num")).scalar_one()
    finally:
        engine.dispose()

    assert version.startswith("18")


def test_opa_has_activated_the_bundle() -> None:
    with urllib.request.urlopen(f"{OPA_URL}/health?bundles=true", timeout=5) as answer:
        assert answer.status == 200
