# Domain-peer research

## Purpose

Find out how production projects in the product's domain are built, so that the stack chosen in ADR-0001 rests on evidence rather than on the brief's proposal or on what you remember. The notes go in `scaffold/session/research.md` and become the ADR's context and its table of peers.

You do this in Stage 2, once the owner has confirmed the playback in `scaffold/session/brief.md`.

## Required content

### Choose three to six peers

Pick three to six production-grade projects in the product's domain.

- **Same domain** means they solve the product's core requirement: the thing the confirmed playback says the product cannot get wrong. Using the same technology does not make a project a peer. Do not choose peers because they use the stack the brief proposed, because that would confirm the proposal instead of testing it.
- **Production-grade** means other people run it in production, it is maintained, and its documentation says how it is deployed. A tutorial or an abandoned prototype tells you little about what survives real users.
- **Prefer open source,** because you can read its code, dependencies and CI configuration instead of inferring its stack from marketing pages. Include a closed product only where it is the domain's reference point, and only for what it publishes about itself.

Fewer than three peers cannot show where the domain converges. More than six rarely adds evidence and costs the owner reading time at Gate 1.

If the owner fixed a technology, the research still compares architectures: note which peers share the fixed technology, and what all of them teach about the parts the owner left open.

### What to record for each peer

For each peer, record the following, with a link for each fact:

- what the project is, in one sentence;
- its stack: language and runtime, storage, how it does background work, how it is deployed;
- the architectural decisions that bear on this product's core requirement;
- operational lessons the project has published, such as incident reports, scaling notes, upgrade guides or long-running issues.

When the brief does not say what goes wrong for the people the product serves, also record the users' pains each peer documents, in its issues, release notes or documentation, each with its link. `docs/PRODUCT.md` draws its problem statement from them instead of inventing one.

### Synthesise

Then answer four questions in the notes. The answers become the ADR's context, the guarantees in `docs/PRODUCT.md`, and the line between `v1.0.0` and the later horizons in the roadmap.

1. Where do the peers converge?
2. Where does the brief's proposed stack diverge from them, and is the divergence justified for this product?
3. Which guarantees do the peers treat as non-negotiable in this domain?
4. What do the peers treat as core, and what do they treat as an extension?

Answer the second question even when the brief proposed no stack: then say what the peers' convergence implies for the choices that are open. Take a position in each answer. A list of facts with no conclusion hands the decision to the owner without the evidence organised for them.

### Source every claim

Every claim about a peer carries a link to a source you opened in this session: a file in its repository, a page of its documentation, a release note or an issue. Do not write facts about peers from memory. What you remember may be out of date or wrong, and the owner must be able to check each claim.

If you cannot open web pages at all, stop and tell the owner before you write anything about peers. The owner may waive the requirement. If they do, record their words in the notes and mark each claim you could not check as unverified; the ADR will then state that its research was unverified and that the owner waived the requirement. Still give each peer the address of its project page, marked as not opened, so the owner can check it later.

If you can open some pages but not others, your access is partial, and you need no waiver as long as every claim you make is sourced. Record in the notes which hosts or sources could not be opened, and make no claim that rests on them: take each fact from a source you did open, or leave it out. Name a source that would not open where you would have cited it, instead of dropping it silently. Then say, in the notes and in the ADR's trade-offs, what that leaves uncertain, such as a vendor's documentation you could read only through its repository.

### Identify the quality gates

Once a stack is emerging, identify its standard quality gates: the formatter, the linter, type checking, the test runner and its strict modes, a dependency audit, static analysis, and checks that generated code still matches its source. The peers' CI configuration is the best evidence of what is standard for the stack, so link to it.

Name the gates in the notes. Do not install, configure or run any of them. The first session writes no code, build files or language CI; these tools arrive with the scaffold sub-issue. The names you record here become that sub-issue's acceptance criteria in the roadmap manifest, and the stack discipline in `AGENTS.md`.

### Where the notes go

Write the notes in `scaffold/session/research.md`: one section per peer, then the synthesis, then the quality gates, then any waiver or source you could not open. Commit and push the file when the stage ends, so a later session can resume from it.

## The bar

- Every claim about a peer links to a source opened in this session, or is marked unverified under a waiver the owner gave in words you recorded.
- Every host or source that could not be opened is named in the notes, no claim rests on it, and the notes and the ADR say what it leaves uncertain.
- Each peer solves the product's core requirement. Open-source peers are preferred, and any closed one is there because it is the domain's reference point.
- The synthesis takes a position on the brief's proposal and gives the evidence for it.
- Someone else could build the ADR's table of peers from these notes alone.
- The quality gates of the emerging stack are named, each with a link, and nothing was installed.

## Example

An excerpt from Lendwell's notes. The peer names and links are invented for this example; yours are real projects whose sources you opened.

```markdown
## Peers

### Toolshare
- Open-source lending software run by about forty tool libraries. [About](https://example.org/toolshare/about)
- Stack: one server-rendered web service and a relational database, installed from a single package. [Install guide](https://example.org/toolshare/install)
- Core requirement: overlapping loans are rejected by a database constraint, not only by application code. [Schema](https://example.org/toolshare/schema)
- Lesson: double-bookings appeared under load until that constraint was added. [Release notes 2.3](https://example.org/toolshare/releases/2.3)

### Lendbox
...

### Shedkeeper
...

## Synthesis

1. Converge: all three run one web service; the two that hold up under load reject overlaps in the database.
2. The brief proposed "a web app" and left the database open. A web app matches the peers. Leaving the database open does not: Shedkeeper's store has no transactions and let double-bookings through, so the database must be one that can reject overlaps itself.
3. Non-negotiable: a tool is never lent twice for overlapping dates; members' contact details stay within their library.
4. Core: catalogue, reservations, returns. Extension: fees and deposits, several branches per library, reminder messages.

## Quality gates (named, not installed)

- The formatter, linter and type checker that Toolshare and Lendbox both run in CI. [Toolshare CI](https://example.org/toolshare/ci)
- ...
```

## See also

Optional reading: the Context section of `baas.to`'s ADR-0001 shows where research like this ends up in another project. Read it for its shape and depth, not its content: your project's decisions come from your own brief and research, even if its domain is close to yours. Nothing here depends on opening it: [baas.to's ADR-0001](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/docs/adr/0001-go-pgx-river-stack.md).
