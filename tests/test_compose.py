"""Compose publishes only the gateway and the review service by default, and every
port it publishes, the test profile's included, is on 127.0.0.1 (ADR-0001). The
checker runner reads the checkouts read-only and reaches only the gateway."""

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
    assert [volume["read_only"] for volume in service["volumes"]] == [True]
    assert list(service["networks"]) == ["gateway-checker"]
    assert compose["networks"]["gateway-checker"]["internal"] is True
    assert "environment" not in service
