# Lendwell — Product Specification

Lendwell is booking software for community tool libraries: one place for the catalogue, reservations and returns.

## Problem

- Popular tools are double-booked, because reservations live in a shared spreadsheet.
- Members cannot see what is available without emailing a volunteer.
- Nobody knows which tools are overdue until a member asks for one.

## Target Users

- **Members** borrow tools. They need to see availability and reserve without waiting for a reply.
- **Volunteers** run the counter. They need the day's pick-ups and returns in one list.
- **Coordinators** run the library. They need to know which tools are overdue or damaged.

## Product Model and Scope

`v1.0.0` includes the catalogue, reservations and returns for one library with one branch. Multi-branch libraries come later, as the roadmap's horizons say.

## Guarantees

1. A tool is never reserved twice for overlapping dates.
2. A confirmed reservation survives a restart.
3. A member's contact details are visible only to the volunteers and coordinators of their library.

## Architecture and Data Model

One booking service serves the web pages and stores everything in PostgreSQL.

- `tools`: one row per lendable item, with its condition.
- `members`: one row per borrower.
- `reservations`: a tool, a member and a date range; an exclusion constraint rejects overlaps.

## Non-Goals for `v1.0.0`

- Payments, fees and deposits.
- Libraries with more than one branch.
- A native mobile app; the web pages work on phones.
