"""Compose publishes only the gateway and the review service by default, and every
port it publishes, the test profile's included, is on 127.0.0.1 (ADR-0001). The
checker runner reads the checkouts read-only and reaches only the gateway. Each
credential's volume is mounted only by the services that need it, and no
service gets a password through its environment."""

import json
import subprocess
from typing import Any

DEFAULT = {"gateway": [("127.0.0.1", "8400")], "review": [("127.0.0.1", "8401")]}


def config(*options: str) -> Any:
    return json.loads(
        subprocess.run(
            ["docker", "compose", *options, "config", "--format", "json"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    )


def published_ports(*options: str) -> dict[str, list[tuple[str, str]]]:
    return {
        name: [(port["host_ip"], port["published"]) for port in service["ports"]]
        for name, service in config(*options)["services"].items()
        if "ports" in service
    }


def test_only_the_gateway_and_the_review_service_publish_ports() -> None:
    assert published_ports() == DEFAULT


def test_the_test_profile_adds_only_postgresql_and_opa_on_loopback() -> None:
    assert published_ports("--profile", "*") == DEFAULT | {
        "postgres-test": [("127.0.0.1", "55432")],
        "opa-test": [("127.0.0.1", "58181")],
    }


def test_the_checker_runner_only_reads_and_reaches_only_the_gateway() -> None:
    compose = config()
    service = compose["services"]["checker-runner"]

    assert service["read_only"] is True
    assert service["tmpfs"] == ["/tmp"]
    assert [(v["source"], v["read_only"]) for v in service["volumes"]] == [
        ("checkouts", True)
    ]
    assert list(service["networks"]) == ["gateway-checker"]
    assert compose["networks"]["gateway-checker"]["internal"] is True
    assert "environment" not in service


# The services that may mount each credential's volume.
CREDENTIALS = {
    "secrets-postgres": {"credentials", "postgres", "setup"},
    "secrets-gateway": {"credentials", "setup", "gateway", "decision-log"},
    "secrets-review": {"credentials", "setup", "review"},
    "secrets-demo": {"credentials", "setup", "demo"},
}


def test_each_credential_reaches_only_the_services_that_need_it() -> None:
    services = config("--profile", "*")["services"]

    mounted: dict[str, set[str]] = {volume: set() for volume in CREDENTIALS}
    for name, service in services.items():
        for volume in service.get("volumes", []):
            if volume["source"] in mounted:
                mounted[volume["source"]].add(name)

    assert mounted == CREDENTIALS


def test_no_service_gets_a_password_through_its_environment() -> None:
    services = config("--profile", "*")["services"]

    for name, service in services.items():
        for key, value in (service.get("environment") or {}).items():
            if name == "postgres-test":
                continue  # the test profile's database, from .env
            assert "PASSWORD" not in key or key.endswith("_FILE"), (name, key)
            if key.endswith("DATABASE_URL"):
                userinfo = value.split("@")[0].split("//")[1]
                assert ":" not in userinfo, (name, key)


def test_the_stack_database_survives_restarts_and_the_demo_reaches_two_doors() -> None:
    services = config("--profile", "*")["services"]

    # The stack's data outlives a restart; the tests' starts empty each time.
    assert "tmpfs" not in services["postgres"]
    assert [(v["source"], v["target"]) for v in services["postgres"]["volumes"]] == [
        ("secrets-postgres", "/run/briarhedge/postgres"),
        ("postgres", "/var/lib/postgresql"),
    ]
    assert services["postgres-test"]["tmpfs"] == ["/var/lib/postgresql"]
    assert sorted(services["demo"]["networks"]) == ["gateway", "review"]
