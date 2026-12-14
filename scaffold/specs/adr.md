# Stack decision: ADR-0001

## Purpose

ADR-0001 records which stack the product uses and why, traced to the product's requirements and to evidence from peers. A later contributor reads it before proposing a different database; the owner approves it at Gate 1, together with `docs/PRODUCT.md`.

## Required content

The file is `docs/adr/0001-<slug>.md`, where the slug names the decision in a few lowercase words joined by hyphens, for example `docs/adr/0001-single-service-relational-database.md`. Keep exactly one file that matches `docs/adr/0001-*.md`.

You write it in Stage 3 from the confirmed playback in `scaffold/session/brief.md` and the notes in `scaffold/session/research.md`. Do not link to either file, or to anything else under `scaffold/`, because `finish` removes that directory; quote or summarise what you need instead.

### Header

Under the title, three lines, each with the field's name and a colon:

```markdown
- **Status:** Proposed
- **Date:** 2026-12-09
- **Decision makers:** `octo`
```

The status is `Proposed` while the ADR waits for Gate 1 and `Accepted` once the owner approves it. The date is the day of the decision, as `YYYY-MM-DD`. The decision makers are the owner, by GitHub login.

### Context

- What the brief proposed, in its own words or a faithful summary.
- The constraints, sorted into fixed and open as in the confirmed playback. State a fixed constraint as the owner's decision and do not argue for it after the fact; the reason it holds is that the owner fixed it.
- The peers reviewed, as a table with one row per peer and a link in each row. Useful columns are the peer, the link, its stack, and what it tells us about this product.
- The problems found in the brief's proposal, if any, each with its evidence. If you found none, say so.
- If the owner waived the sourcing requirement because you had no web access, say here that the research was unverified and that the owner waived the requirement, quoting their words. Still link each peer row to the project's own page, so a reader can check it later.

### Decision

The stack by component, each with its reason. Components are, for example, the language and runtime, the framework, storage, background work, the user interface and how the product is deployed. Each reason points to a product requirement, by guarantee number where one applies, or to peer evidence, by peer name.

Also say what the decision rules out: a component the product deliberately does without, or a kind of dependency it must not take on. `AGENTS.md` turns these into hard boundaries, and stating them stops a later contributor from adding one because it looked forgotten.

### Alternatives considered

Each alternative, with the reason it was not chosen. Always include the brief's own proposal: the owner made it and deserves to see it tested, and a later reader needs to know it was weighed. If you adopted the proposal, say so here, give the evidence that confirmed it, and list what else you weighed. If the brief proposed no stack, say that, and list the strongest alternatives the peers suggest.

### Consequences

The positive consequences first, then the trade-offs, each with its mitigation. A trade-off with no mitigation is still listed, together with what would make you revisit the decision. If your web access was partial, list under the trade-offs which sources could not be opened and what that leaves uncertain.

### Review notes

What the challenge pass changed. If it changed nothing, which questions it tested and why the decision held.

### The challenge pass

Before the owner sees the ADR, it gets an adversarial read.

**Who runs it.** A fresh agent, where your harness can dispatch one. Give it the ADR, `docs/PRODUCT.md`, the research notes and the questions below, and ask it to find where the decision fails; a reader with no stake in the draft sees what its author cannot. Where no fresh agent is available, run the pass yourself, after the draft is finished and as a separate step, reading as a critic whose job is to reject the decision.

**What it asks.** At least these questions:

1. Does any component force two runtimes or concurrency models to coexist?
2. Is there a point where two systems must both be written for one operation to be durable?
3. Does the stack add infrastructure that the peers manage without?
4. Does it tie the product to one vendor?
5. Can the target user operate it?
6. Does any single entity carry requirements that contradict each other?
7. What does the road to `v1.0.0` need that the stack makes hard?

Add questions the product calls for. One that suits most products: does each guarantee in `docs/PRODUCT.md` have a component in the decision that enforces it?

**What you do with the findings.** Fold each one into the ADR, and into `docs/PRODUCT.md` where it concerns the product. Then record in the review notes what the pass changed, so the owner can see that the decision was challenged and what the challenge found.

### Gate 1

When `docs/PRODUCT.md` and the ADR are written, challenged, committed and pushed, present the direction to the owner:

- the recommended stack, one line per component;
- what changed from the brief and why, with the peer evidence;
- the alternatives, and why each was not chosen;
- the open risks: the trade-offs, and anything the research could not verify;
- where to read both documents, since Gate 1 approves them together.

Then stop. Nothing later is written until the owner approves, because the roadmap, the agent guide and the GitHub issues all assume this direction. If the owner asks for changes, make them and present the changed parts again. When the owner approves, record their words exactly as they gave them:

```
scaffold/first-session record gate 1 --text "<the owner's words>"
```

Set the ADR's status to `Accepted`, then commit and push it with the session state. Record only an approval the owner actually gave, in their words: the record is your statement of what they said, and the check counts it as the approval.

## The bar

- Every choice traces to a product requirement or to peer evidence.
- A constraint the owner fixed is recorded as the owner's constraint, not justified after the fact.
- Trade-offs are stated honestly, including the ones that argue against the decision.
- The brief's proposal is visibly tested against the peers, not dismissed and not adopted without evidence.
- Every peer row links to a source opened in this session, or the owner's waiver is stated in the context.
- The review notes say what the challenge pass changed or tested.

## What the check looks for

`F-ADR` passes when:

- there is exactly one file matching `docs/adr/0001-*.md`;
- among its first 20 lines, one line contains the word `Status`, one the word `Date` and one the word `Decision`, each followed later on the same line by a colon (the "Decision makers" line serves for `Decision`);
- it has a heading with content for each section in the table below;
- at least three table rows contain a link starting with `http://` or `https://`, which the table of peers provides.

| Section | Heading keywords |
| :--- | :--- |
| Context | `context`, `background` |
| Decision | `decision` |
| Alternatives | `alternative`, `alternatives`, `considered`, `rejected`, `options` |
| Consequences | `consequence`, `consequences`, `trade-off`, `trade-offs`, `tradeoffs` |
| Review notes | `review`, `challenge` |

How headings are matched:

- Only headings outside fenced code blocks count.
- When a document has a single level-1 heading, that heading is its title and counts for no section, so the ADR's title does not stand in for the Decision section.
- A keyword matches in any letter case, and only as a whole word or phrase: `decision` matches "Decision", but not "Decisions".
- Each heading counts for at most one required section, so a heading that names two, such as "Decision and Alternatives", satisfies only one of them. Give each required section a heading of its own.
- A section counts only if it has content under its heading. Write at least one sentence directly under each required heading, before any subheading.

`P-GATE-1` passes once the owner's approval of Gate 1 is recorded.

## Example

A short ADR for Lendwell. The peers and their links are invented for this example, and it names components by kind to keep this spec neutral; yours names the actual language, framework and database, and links to real sources.

````markdown
# ADR-0001: One web service on a relational database

- **Status:** Accepted
- **Date:** 2026-12-09
- **Decision makers:** `octo` (owner)

## Context

The brief proposed "a web app on a small server" and left the language and the database open. The owner fixed one constraint: a volunteer must be able to host Lendwell on one small server.

| Peer | Link | Stack | What it tells us |
| :--- | :--- | :--- | :--- |
| Toolshare | [example.org/toolshare](https://example.org/toolshare) | One web service, relational database | One process carries a whole library's traffic. |
| Lendbox | [example.org/lendbox](https://example.org/lendbox) | One web service, relational database, job runner | Overlap checks belong in the database; the job runner only sends reminders. |
| Shedkeeper | [example.org/shedkeeper](https://example.org/shedkeeper) | Web service, document store | Without transactions, double-bookings returned under load. |

The brief's proposal had one problem: with the database left open, a store without transactions could be chosen, and Shedkeeper shows that such a store breaks guarantee 1.

## Decision

- **One web service with server-rendered pages,** in a language the library's volunteers can maintain: one process to install and run on a small server, which is the owner's constraint.
- **A relational database with a constraint that rejects overlapping reservations:** the database refuses a double-booking even when two requests race (guarantee 1), as Toolshare and Lendbox do.
- **No job runner, cache or second runtime for `v1.0.0`:** nothing in its scope needs one, and each would be one more thing for a volunteer to run.

## Alternatives Considered

- **The brief's proposal as written, a web app with the database left open:** kept for the service; the database is now chosen, because leaving it open allowed a store that breaks guarantee 1.
- **A document store:** not chosen; it cannot reject overlapping reservations atomically.
- **A separate browser application with its own build:** not chosen; it adds a second runtime and a build toolchain for a volunteer to maintain.

## Consequences

The decision trades some flexibility in the user interface for a product a volunteer can run alone.

### Positive

- One process and one database to install, back up and upgrade.

### Trade-offs

- Server-rendered pages make offline use on a phone hard. Mitigation: offline use is a non-goal for `v1.0.0`; revisit if a phone app moves from the horizons into a phase.

## Review Notes

A fresh agent ran the challenge pass. It found that the draft's job runner served only reminder messages, which are not in `v1.0.0`, and forced a second process onto a small server, so the decision drops it. It also asked whether the target user can operate the stack: a volunteer installs one service and one database from the guide, which held.
````

## See also

Optional reading: `baas.to`'s ADR-0001, another project's ADR of this kind. Read it for its shape and depth, not its content: your project's decisions come from your own brief and research, even if its domain is close to yours. It predates the alternatives and review notes sections this spec adds. Nothing here depends on opening it: [baas.to's ADR-0001](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/docs/adr/0001-go-pgx-river-stack.md).
