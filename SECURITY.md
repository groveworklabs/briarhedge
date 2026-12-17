# Security Policy

Briarhedge decides whether a coding agent's action may run, holds consequential actions for a human reviewer, and writes their effect. A flaw that lets an agent act without a current allow, approve its own request, reuse an approval for a different change, or write an effect twice defeats the product's purpose, and is a security issue even though the demo runs on synthetic data.

## Supported Versions

During pre-`v1.0.0` development, security fixes for `Briarhedge` reach `main` through pull requests like any change and ship in the next minor or patch release. Once `v1.0.0` is released, security patches will be supported for the latest `v1.x` release line.

## Reporting a Vulnerability

**Please do not report security vulnerabilities via public GitHub Issues.**

Instead, please report them privately using **GitHub Private Vulnerability Reporting** (under the repository's **Security** tab -> **Report a vulnerability**) or by contacting the maintainer directly.

Please include:
- A clear description of the vulnerability and affected component(s).
- Steps to reproduce or a minimal proof-of-concept.
- Potential security impact (e.g., data exposure, privilege escalation, secret disclosure).

You can expect an initial acknowledgment within **48 hours** and a remediation timeline once reproduced.

## Trust Assumptions

Briarhedge's guarantees hold only under these assumptions:

- **Local identities.** An agent is whoever presents one of the bearer tokens in reviewed configuration, and the reviewer is whoever signs in to the one configured reviewer account. There is no identity provider, and tokens do not expire or rotate; configuration holds only their hashes.
- **Loopback only.** Every service runs on one machine, and only the gateway and the review service are reachable, on 127.0.0.1. Anyone who can run code as the operator on that machine can reach both, can read `.env` (the test database's password), and can read the stack's credentials through Docker.
- **Disposable credentials.** The Compose stack generates its database passwords, the agent token and the reviewer password on its first start. It keeps each in a Docker volume that only the services needing it mount, never in an environment variable or on the host's disk, and its configuration holds only hashes. The checker runner mounts none.
- **One person on both sides makes a confirmation.** When the person who runs the agent also holds the reviewer account, a review confirms their own request; it is not a two-person control.

## Core Security Invariants in Scope

- **No effect without a fresh pass and allow:** the gateway writes a preview only after, in the same call, the checker has answered pass with the approved digests and OPA has answered allow under the approved policy revision; any failed or missing answer blocks.
- **Approval binding:** an approval authorises one action record under one policy revision before its expiry, once; the preview's unique reference to it is enforced by PostgreSQL.
- **One effect per operation:** no sequence or timing of calls produces two previews for one operation, or a preview for a rejected one.
- **Agent identity:** the gateway takes the principal only from a verified bearer token; no tool argument names an identity, a digest, a verdict, a diff or a path.
- **Separation of agent and reviewer:** agent tokens do not work at the review service, reviewer sign-in does not work at the gateway, and the gateway's database role cannot record an approval. The review page refuses cross-site requests, runs no script, and shows the diff in the order it is stored, with each character that could reorder or hide text as its code point, and warns when it holds characters outside ASCII, which can look like others.
- **Checker isolation:** code from the agent's checkout runs only in the checker runner, which holds no credential and reaches only the gateway, and there only as the configured command chooses to run it. The runner mounts the checkout read-only and starts every command in a fresh, empty temporary directory, never in the checkout, naming the checkout in `CHECKOUT`; Python processes it starts never import from their working directory, and the bundled checker's installs read no configuration file, so nothing a check leaves in the runner's temporary space changes a later run. So a file in the checkout cannot replace the command's own code or configuration: the bundled checker runs only an exported copy of the patched application, inside the check, and that copy is byte for byte the files the patch holds: a link is written as the path it holds, and no `.gitattributes` rule rewrites a file; and the receipt renderer reads nothing from the checkout. It is not a sandbox against code built to escape a container.
- **Deterministic, read-only simulation:** policy decisions depend only on their input and bundle, and replay changes no stored state.
- **Logs without content:** the decision log and the governance case export hold identifiers, outcome codes, digests and times; never patch text, test output, receipt contents or credentials.
- **Credentials:** configuration holds credentials only as hashes; no credential is committed to the repository.
- **Synthetic data:** tests, fixtures and the demo use only synthetic data and disposable credentials.
- **Local only:** in the release Compose file, only the gateway and the review service publish ports, on 127.0.0.1.
