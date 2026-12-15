## Summary
<!-- Briefly describe what this PR changes and why. -->

## Linked Issue
<!-- Use `Closes #<number>` for the sub-issue this PR completes, or `Refs #<number>` if a later PR will complete it. -->
Closes #

## Type of Change
- [ ] `feat` — New feature or capability
- [ ] `fix` — Bug fix
- [ ] `docs` — Documentation only
- [ ] `refactor` — Code change without behavior change
- [ ] `test` — Tests or fixtures
- [ ] `ci` / `chore` — Tooling, CI, or repo maintenance
- [ ] `security` — Security hardening or vulnerability fix

## Testing & Verification
<!-- Describe how you tested these changes (unit tests, integration tests, manual verification). -->
- [ ] Added/updated automated tests
- [ ] Verified locally

## Project Invariants (check all that apply)
- [ ] OPA failures block and record the bundle revision (invariant 1)
- [ ] Previews need a fresh pass with the approved digests, checked in Python; no cached answers (invariant 2)
- [ ] Dispatch compares the whole action record, revision and expiry on the database clock (invariant 3)
- [ ] Dispatch order and its single transaction are unchanged (invariant 4)
- [ ] Unique constraints stay; retries of a completed operation write nothing (invariant 5)
- [ ] Principal only from the verified token; no digest, verdict, diff, path or identity parameters (invariant 6)
- [ ] Agent and reviewer credentials, routes and database roles stay separate (invariant 7)
- [ ] Checkout code runs only in the checker runner (invariant 8)
- [ ] Rego stays deterministic within the capabilities file (invariant 9)
- [ ] Replay stays read-only (invariant 10)
- [ ] Logs and exports from committed rows, allowlisted fields only (invariant 11)
- [ ] Credentials only as hashes (invariant 12)
- [ ] No secrets or real personal data in code, fixtures or logs
- [ ] N/A (docs or chore only)
