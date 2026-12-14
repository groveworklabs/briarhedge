# Product specification

## Purpose

`docs/PRODUCT.md` says what the product is, who it is for, what `v1.0.0` includes, and which guarantees it never breaks. The other documents take their direction from it: the ADR chooses a stack that can keep its guarantees, and the invariants in `AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md` and the pull request template are derived from them.

You write it in Stage 3, together with the ADR, from the confirmed playback in `scaffold/session/brief.md` and the notes in `scaffold/session/research.md`. The owner approves both documents at Gate 1.

## Required content

1. **Name and one-sentence positioning.** The title names the product, and the first paragraph says in one sentence what it is and for whom. A reader who stops there should know whether the product is meant for them.
2. **Problem statement as concrete pains.** List the specific things that go wrong today for the people the product serves, as they would describe them. A pain is something that happens ("a popular tool is promised to two members for the same weekend"), not an abstraction ("inefficient processes"). Concrete pains let a reader judge whether the product solves them. When the brief does not give the users' pains, do not invent them: draw them from the pains the research notes record from the peers' issues, release notes or documentation. Attribute each pain to its source by naming the peer and linking the page, and say that the list is drawn from the research for the owner to confirm at Gate 1.
3. **Target users and what each needs.** Name each kind of user and the one or two things each needs from the product. Different users need different things, and the roadmap's phases are built around those needs.
4. **Product model: what `v1.0.0` includes and what comes later.** Draw the line from the playback's definition of `v1.0.0` and from what the peers treat as core and as extension. What comes later becomes the horizons in the roadmap. If the product has editions or a business model, such as a hosted and a self-hosted edition, describe it here.
5. **The few non-negotiable guarantees.** Three to six statements the product never breaks, numbered so that other documents can refer to them. Draw them from what the peers treat as non-negotiable and from the owner's requirements. Keep the list short: a guarantee that is not truly non-negotiable dilutes the ones that are.
6. **System architecture and data model, with a diagram where it helps.** Show the components, what each owns and how data moves between them, then the main entities, their relationships, and the constraints that enforce the guarantees. It must agree with the ADR's decision, so write the two documents side by side.
7. **Explicit non-goals for `v1.0.0`.** Things a reader would otherwise assume are in scope, each stated plainly. Include the non-goals from the confirmed playback.

Do not link to anything under `scaffold/`, because `finish` removes that directory before the pull request merges.

## The bar

- Nothing in it would read true of a different product. If you could put another product's name on it and every sentence still held, it says nothing yet.
- Every pain comes from the owner, or from the research with its source attributed and marked for the owner to confirm at Gate 1.
- Every guarantee is testable: a test or a review could show whether it holds. "Reservations are reliable" is not testable; "a confirmed reservation survives a restart" is.
- The non-goals name things a reader would otherwise assume are in scope. For a booking product, "no payments" is a useful non-goal; "no space travel" is not.
- The guarantees can serve as the source for the invariants in `AGENTS.md`, the security invariants in `SECURITY.md`, and the checklists in `CONTRIBUTING.md` and the pull request template. A guarantee you would not want a reviewer to check on every pull request does not belong in the list.
- It agrees with the ADR, the confirmed playback and the research notes.

## What the check looks for

`F-PRODUCT` passes when `docs/PRODUCT.md` has a heading with content for each section below. A heading needs to contain only one of the section's keywords, so you can name sections in the product's own terms.

| Section | Heading keywords |
| :--- | :--- |
| Problem | `problem`, `pain`, `why` |
| Users | `user`, `users`, `audience`, `customer`, `customers`, `who` |
| Product model | `model`, `scope`, `strategy`, `edition`, `editions`, `includes` |
| Guarantees | `guarantee`, `guarantees`, `invariant`, `invariants`, `non-negotiable`, `principle`, `principles` |
| Architecture and data model | `architecture`, `data model`, `design` |
| Non-goals | `non-goal`, `non-goals`, `out of scope`, `not building` |

How headings are matched:

- Only headings outside fenced code blocks count.
- When a document has a single level-1 heading, that heading is its title and counts for no section.
- A keyword matches in any letter case, and only as a whole word or phrase: `problem` matches "1. Problem Statement", but `design` does not match "Designers".
- Each heading counts for at most one required section, so a heading that names two, such as "Users and Their Problems", satisfies only one of them. Give each required section a heading of its own.
- A section counts only if it has content under its heading. Write at least one sentence directly under each required heading, before any subheading.

The name and positioning are not matched by heading; they belong in the title and the first paragraph.

## Example

A short `docs/PRODUCT.md` for Lendwell. A real one says more in each section, in the same shape. The architecture names components by kind to keep this spec neutral; yours names what the ADR chose.

````markdown
# Lendwell — Product Specification

Lendwell is booking software that lets a community tool library lend its tools without double-booking them.

## Problem

- Reservations live in a shared spreadsheet, so a popular drill is promised to two members for the same weekend.
- Members cannot see what is available without emailing a volunteer and waiting for a reply.
- Nobody notices an overdue tool until the next member asks for it.

## Target Users

- **Members** borrow tools. They need to see what is free and reserve it without waiting for anyone.
- **Volunteers** staff the counter. They need the day's pick-ups and returns in one list.
- **Coordinators** run the library. They need to know which tools are overdue or damaged.

## Product Model and Scope

`v1.0.0` serves one library with one branch: its catalogue, reservations and returns, installed by a volunteer on one small server. Fees, deposits and libraries with several branches come later.

## Guarantees

1. A tool is never reserved twice for overlapping dates.
2. A reservation the member was told is confirmed survives a restart.
3. A member's contact details are visible only to the volunteers and coordinators of their library.

## Architecture and Data Model

One web service serves the pages and owns all data, which it keeps in a relational database.

```mermaid
flowchart LR
    Member --> Service["Web service"]
    Volunteer --> Service
    Service --> DB[("Relational database")]
```

- `tools`: one row per lendable item, with its condition.
- `members`: one row per borrower, with contact details and their library.
- `reservations`: a tool, a member and a date range. A database constraint rejects overlapping ranges for the same tool, which enforces guarantee 1.

## Non-Goals for `v1.0.0`

- Payments, fees and deposits.
- Libraries with more than one branch.
- A native phone app; the pages work on phones.
````

## See also

Optional reading: `baas.to`'s product specification, another project's version of this document. Read it for the shape and depth of a finished one, not for its content: your project's decisions come from your own brief and research, even if its domain is close to yours. Nothing here depends on opening it: [docs/PRODUCT.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/docs/PRODUCT.md).
