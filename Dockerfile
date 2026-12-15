# syntax=docker/dockerfile:1
# Every tool and base image is pinned here by digest; Dependabot keeps them current.

FROM openpolicyagent/opa:1.23.2-static@sha256:b80fa434c2b3bc6ebe218cb5d49dc4569eaf9fa2c17f49240345c87e63983de3 AS opa
FROM ghcr.io/open-policy-agent/regal:0.43.0@sha256:29460f0ec1340d37f6c0c74bcbd88dd232fd8382c7a2337f0684415bd4c46da1 AS regal
FROM ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 AS uv
FROM python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e AS python


# The capabilities file: every built-in of the pinned OPA except those OPA marks
# non-deterministic, so a decision depends only on its input and bundle.
FROM python AS capabilities
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY --from=opa /opa /usr/local/bin/opa
RUN opa capabilities --current | python -c 'import json, sys; c = json.load(sys.stdin); c["builtins"] = [b for b in c["builtins"] if not b.get("nondeterministic")]; json.dump(c, sys.stdout)' > /capabilities.json

# OPA with the capabilities file at /capabilities.json, for make's policy targets.
FROM opa AS opa-cli
COPY --from=capabilities /capabilities.json /capabilities.json

FROM opa-cli AS bundle
COPY policy /policy
RUN ["/opa", "build", "--bundle", "/policy", "--capabilities", "/capabilities.json", "--ignore", "*_test.rego", "--output", "/tmp/bundle.tar.gz"]

# The OPA server loading the one built bundle. Decision logging stays off.
FROM opa AS opa-server
COPY --from=bundle /tmp/bundle.tar.gz /bundle.tar.gz
CMD ["run", "--server", "--addr=0.0.0.0:8181", "--skip-version-check", "--bundle", "/bundle.tar.gz"]

FROM python AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app
WORKDIR /src
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src src
RUN uv sync --locked --no-dev --no-editable

# The gateway, the review service and the checker runner, by subcommand.
FROM python AS app
COPY --from=build /app /app
USER 10001:10001
ENTRYPOINT ["/app/bin/briarhedge"]
