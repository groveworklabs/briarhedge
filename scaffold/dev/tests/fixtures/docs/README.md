# Lendwell

Booking for community tool libraries.

> **Status:** pre-release. `v0.1.0` is in progress, and none of the capabilities below is available yet.

## Why Lendwell?

Community tool libraries lend drills, ladders and sewing machines to their members, and most still run on a spreadsheet and a shared inbox. Volunteers double-book popular tools, members cannot see what is available, and nobody knows which tools are overdue. Lendwell gives a library one place for its catalogue, its reservations and its returns.

## Architecture

```mermaid
flowchart LR
    Member["Member"] --> Web["Web pages"]
    Volunteer["Volunteer"] --> Web
    Web --> Service["Booking service"]
    Service --> DB[("PostgreSQL")]
```

One booking service owns the catalogue, reservations and returns, and stores them in PostgreSQL. The data model is in `docs/PRODUCT.md`.

## Core Capabilities (`v1.0.0` Scope)

- **Catalogue:** volunteers list tools with their condition.
- **Reservations:** members reserve an available tool for a date range; overlapping reservations are rejected.
- **Returns:** volunteers check tools back in and record their condition.

## Tech Stack

- Python with Django for the booking service and its pages.
- PostgreSQL for all data.

The reasons are in `docs/adr/0001-stack.md`.

## Documentation

- [Product specification](docs/PRODUCT.md)
- [Roadmap to `v1.0.0`](docs/ROADMAP.md)
- [Stack decision](docs/adr/0001-stack.md)
- [Agent guide](AGENTS.md)
- [Contributing](CONTRIBUTING.md) and [Security policy](SECURITY.md)

## License

MIT. See [LICENSE](LICENSE).
