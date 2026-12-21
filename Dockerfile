# syntax=docker/dockerfile:1
# Every tool and base image is pinned here by digest; Dependabot keeps them current.

# The parcel-desk pin, which the Makefile reads from here. Move both together,
# after reading that release's CHANGELOG.md, and move the checker group in
# pyproject.toml with them.
ARG PARCEL_DESK_TAG=v0.1.0
ARG PARCEL_DESK_COMMIT=135e4a7249c28c22dc069b33a24c7c17b25306c6

FROM openpolicyagent/opa:1.23.2-static@sha256:b80fa434c2b3bc6ebe218cb5d49dc4569eaf9fa2c17f49240345c87e63983de3 AS opa
FROM ghcr.io/open-policy-agent/regal:0.45.0@sha256:9547ecb817630984044c32fa78a84613fbeb0048324c07ea0003086ae0fb17d7 AS regal
FROM alpine/git:2.56.1@sha256:af4922c521d27bb75cb34e3c88c763134fec1d454a8e1f857a17558f5ea52fb1 AS git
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

# The policy revision: the git tree hash of policy/, the hash that
# `git rev-parse HEAD:policy` gives once those files are committed.
FROM git AS revision
WORKDIR /src
COPY policy policy
RUN git init --quiet && git add policy && git write-tree --prefix=policy/ > /revision

FROM capabilities AS bundle
COPY policy /policy
COPY --from=revision /revision /revision
RUN opa build --bundle /policy --capabilities /capabilities.json --ignore "*_test.rego" \
      --revision "$(cat /revision)" --output /bundle.tar.gz

# The OPA server loading the one built bundle, and watching it: a bundle copied
# over /bundle.tar.gz takes effect with its revision. Decision logging stays off.
FROM opa AS opa-server
COPY --from=bundle /bundle.tar.gz /bundle.tar.gz
CMD ["run", "--server", "--addr=0.0.0.0:8181", "--skip-version-check", "--watch", "--bundle", "/bundle.tar.gz"]

FROM python AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app
WORKDIR /src
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src src
RUN uv sync --locked --no-dev --no-editable

# parcel-desk at the pinned tag, refused unless the tag names the pinned commit.
FROM git AS parcel-desk
ARG PARCEL_DESK_TAG
ARG PARCEL_DESK_COMMIT
RUN git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$PARCEL_DESK_TAG" \
      https://github.com/groveworklabs/parcel-desk.git /clone \
 && test "$(git -C /clone rev-parse HEAD)" = "$PARCEL_DESK_COMMIT" \
 && mkdir /parcel-desk && git -C /clone archive HEAD | tar -x -C /parcel-desk

# The wheels the bundled checker installs, from the locked checker group.
FROM python AS wheels
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv export --locked --only-group checker --no-emit-project --output-file /requirements.txt \
 && pip download --quiet --disable-pip-version-check --no-deps --require-hashes \
      --only-binary :all: --dest /wheels --requirement /requirements.txt

# The checker runner: the application with git and uv, and the bundled checker's
# inputs, parcel-desk and its wheels, because the runner reaches no index.
FROM python AS checker-runner
RUN apt-get update && apt-get install --yes --no-install-recommends git \
 && rm -r /var/lib/apt/lists
COPY --from=uv /uv /usr/local/bin/uv
COPY --from=parcel-desk /parcel-desk /opt/parcel-desk
COPY --from=wheels /wheels /opt/wheels
COPY --from=build /app /app
# The checkouts volume takes this directory's owner when first mounted.
RUN mkdir /checkouts && chown 10001:10001 /checkouts
USER 10001:10001
ENTRYPOINT ["/app/bin/briarhedge"]

# The gateway, the review service and the stack's setup, by subcommand.
FROM python AS app
COPY --from=build /app /app
# The configuration volume takes this directory's owner when first mounted.
RUN mkdir /etc/briarhedge && chown 10001:10001 /etc/briarhedge
USER 10001:10001
ENTRYPOINT ["/app/bin/briarhedge"]
