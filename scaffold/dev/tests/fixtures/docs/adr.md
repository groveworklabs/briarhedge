# ADR-0001: Adopt Django and PostgreSQL

- **Status:** Accepted
- **Date:** 2026-12-09
- **Decision Makers:** `octo`

---

## Context

The brief proposed one web application with a relational database and left the language open. The owner fixed one constraint: a volunteer must be able to host Lendwell on one small server. The language, the framework and the database were open.

Peers reviewed:

| Peer | Link | Stack | What it tells us |
| :--- | :--- | :--- | :--- |
| Toolshare | [example.org/toolshare](https://example.org/toolshare) | Django, PostgreSQL | One server process carries a library's traffic. |
| Lendbox | [example.org/lendbox](https://example.org/lendbox) | Rails, PostgreSQL | Overlap checks belong in the database, not only in code. |
| Shedkeeper | [example.org/shedkeeper](https://example.org/shedkeeper) | Node.js, MongoDB | Without transactions, double-bookings return under load. |

The brief's proposal had no problem beyond leaving the database open.

## Decision

- **Python with Django** for the booking service and its pages: one process, server-rendered pages, and an admin that volunteers can use from the first day.
- **PostgreSQL** for all data: its exclusion constraints reject overlapping reservations, which is guarantee 1.

## Alternatives Considered

- **Rails with PostgreSQL:** equally capable; not chosen because the library's volunteers know Python.
- **Node.js with MongoDB:** not chosen because it cannot reject overlapping reservations atomically.

## Consequences

### Positive

- One process and one database to run on a small server.

### Trade-offs

- Django's admin shapes the volunteer screens. Mitigation: replace them one screen at a time after `v1.0.0`.

## Review Notes

The challenge pass asked whether any component forces two runtimes to coexist. It found that a separate task queue was not needed for `v1.0.0`, so the decision drops it.
