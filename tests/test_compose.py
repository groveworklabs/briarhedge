"""Compose publishes only the gateway and the review service by default, and every
port it publishes, the test profile's included, is on 127.0.0.1 (ADR-0001)."""

import json
import subprocess

DEFAULT = {"gateway": [("127.0.0.1", "8400")], "review": [("127.0.0.1", "8401")]}


def published_ports(*options: str) -> dict[str, list[tuple[str, str]]]:
    config = subprocess.run(
        ["docker", "compose", *options, "config", "--format", "json"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return {
        name: [(port["host_ip"], port["published"]) for port in service["ports"]]
        for name, service in json.loads(config)["services"].items()
        if "ports" in service
    }


def test_only_the_gateway_and_the_review_service_publish_ports() -> None:
    assert published_ports() == DEFAULT


def test_the_test_profile_adds_only_postgresql_and_opa_on_loopback() -> None:
    assert published_ports("--profile", "*") == DEFAULT | {
        "postgres-test": [("127.0.0.1", "55432")],
        "opa-test": [("127.0.0.1", "58181")],
    }
