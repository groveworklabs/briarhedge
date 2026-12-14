# Lendwell — Agent Guide

This file is the canonical guide for every coding agent working on Lendwell. Read these before making structural changes:

- Product specification: `docs/PRODUCT.md`
- Roadmap and issue map: `docs/ROADMAP.md`
- Stack decision: `docs/adr/0001-stack.md`
- Branch, commit and pull request conventions: `CONTRIBUTING.md`
- Security invariants: `SECURITY.md`

## 1. Architecture Summary and Hard Boundaries

Lendwell is one Django service backed by PostgreSQL.

- Only the booking service writes to the database.
- Do not add a second runtime, a task queue or a document database without a new ADR.

## 2. Non-Negotiable Invariants

1. **No double-booking.** The database's exclusion constraint rejects overlapping reservations; application code never replaces it. Prevents two members arriving for one drill.
2. **Confirmed means durable.** A reservation is confirmed only after its transaction commits. Prevents a confirmation for a reservation that was lost.
3. **Contact details stay inside the library.** Only the library's volunteers and coordinators see a member's contact details. Prevents leaking members' addresses.

## 3. Stack Discipline

- Every schema change is a migration, committed with the code that needs it.
- There are no verification commands yet. The scaffold sub-issue of `v0.1.0` establishes them, and this section will name them.

## 4. Git, Branch and Pull Request Workflow

- Each sub-issue owns one branch named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues.
- Each pull request addresses exactly one sub-issue. The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.
- Pull request titles follow Conventional Commits, as `CONTRIBUTING.md` describes.
