# Brief and playback

## Purpose

Turn whatever the owner gave you into a playback they confirm: what the product is, what `v1.0.0` means, which constraints are fixed and which are open, the license, and the non-goals they already know. Every later stage builds on this playback, so a misunderstanding here is the most expensive one to undo.

## Required content

### Capture the brief verbatim

Before you ask anything, copy the brief word for word into `scaffold/session/brief.md`. The brief is whatever the owner provided to start: the README the repository was created with, their opening message, or both. Say where each part came from.

Keep the owner's exact words. The research stage tests what they proposed, the ADR quotes it, and a later session that resumes the work has only this file, not your conversation.

If `README.md` begins with the line `<!-- scaffold:template-readme -->`, it is Scaffold's own README and not part of the brief.

As the stage goes on, add to the same file each question you asked with the owner's answer in their own words, then the playback as the owner confirmed it, and last, under a `## Confirmation` heading, the owner's words confirming it. Commit and push the file, because a session can end at any time and the next one starts from what is pushed.

### What to ask and what not to

Ask only what the brief leaves open and what changes the product or the stack. Before each question, check whether any answer the owner could give would change what you build or how you would choose the stack. If no answer would, do not ask it.

- Ask one question at a time. The answer to one question often settles the next, and a list of questions tends to get a short answer to each.
- Do not ask what the brief already answers. It costs the owner time and tells them you did not read it.
- Do not ask the owner to pick a language, framework or database unless the brief raised it. Choosing the stack is the research stage's job, and an answer given now would turn a guess into a constraint.
- Do not ask about things the roadmap will settle, such as the order in which features arrive.
- State smaller details as assumptions instead of asking about them. A detail with a likely answer you can state, such as which stores "two app stores" means, goes into the playback as an assumption, labelled as yours, for the owner to correct when they read it.

A detailed seed README may need one or two questions. For a one-line brief, aim for at most six, asked one at a time; three or four usually suffice: who the product is for, what `v1.0.0` means, whether any constraint is fixed, and the license. Before you ask a fifth or a sixth, check that its answer changes the product or the stack, and if it does not, state it as an assumption instead.

### The playback

When you have what you need, present the brief back to the owner in five parts and ask them to confirm or correct it:

1. **Product statement:** its name, what it is, who it is for, why it should exist, and what makes it distinct from what those people use today. If the owner gives no name, do not spend a question on it: use a descriptive working title, and mark it as a working title in the playback and in the documents you write. The files and issues generated from the manifest carry the name as given, unmarked. List naming the product as a decision for the owner in the pull request; once the owner names it, change `[project] name` in the manifest, and the name wherever you wrote it, then run `render` and `apply` again. `render` installs `CONTRIBUTING.md` and `SECURITY.md` only once, so in those two files also replace the old name wherever it was filled into their fixed text, then run `check` to confirm that `F-CONTRIBUTING` and `F-SECURITY` pass. After `finish` has removed Scaffold, renaming is an ordinary edit wherever the name appears.
2. **What `v1.0.0` means:** what must be true for the owner to call the product generally available.
3. **Constraints, sorted into fixed and open,** by the rule in the next section.
4. **Distribution and license,** and whether anyone besides the owner will review pull requests. The license becomes the `LICENSE` file, or no file if the owner declares the project proprietary. The answer about reviewers sets how many approvals the `Protect main` ruleset requires; a solo maintainer needs zero, because GitHub does not let anyone approve their own pull request.
5. **Non-goals** the owner already knows.

Label each assumption you made in place of a question, so that the owner can see and correct it.

The stage ends only when the owner confirms the playback in their own words. If they correct something, change the playback and show them the changed parts again. Record the confirmed playback in `scaffold/session/brief.md`, and after it, under a `## Confirmation` heading, the owner's words confirming it, verbatim. Write the heading only once you have the owner's words, so that its presence means the playback was confirmed; never write it to say that a confirmation is missing. Answers to your other questions are not a confirmation of the playback. Until the owner has confirmed it, do not start the research: wait for them.

### Fixed or open

A technology named as the point of the project is fixed: "I want to make a project using Rust" fixes Rust, and the research looks for peers and an architecture that fit it. A technology listed as a proposal is open: research decides whether to keep it.

The difference matters for everything after this stage. An open constraint is a hypothesis that the research stage tests against real projects. A fixed constraint is recorded in the ADR as the owner's decision and is not argued for after the fact.

Where the brief does not make clear which a technology is, ask. The same rule applies to constraints that are not technologies, such as where the product must run, what it may cost, or who will operate it.

### When the brief holds no product idea

A brief can state a constraint without a product, such as "I want to make a project using Rust". Then help the owner reach a product idea. Propose two to four directions that fit the stated constraint, each in a sentence or two saying who it would serve and why it would be worth building, and ask the owner to choose one, combine them, or offer their own.

Do not pick one silently. The owner owns the product's decisions, and everything the first session produces is built on this one. Once the owner has chosen, continue with the questions above.

## The bar

- The owner recognises their idea in the playback, and nothing they did not say is presented as decided.
- The product statement could not describe a different product.
- What `v1.0.0` means is something you could observe, not "feature complete".
- Every fixed constraint traces to the owner's words, and every technology the owner only proposed is listed as open.
- No stack has been chosen yet.
- Every detail you assumed instead of asking is labelled as an assumption in the playback.
- `scaffold/session/brief.md` holds the verbatim brief, each question with its answer, the confirmed playback, and the owner's words confirming it under `## Confirmation`, and it is pushed.

## Example

The owner's opening message:

> We run a tool library in our neighbourhood, and I want to build Lendwell, booking software for it. Something simple, probably a web app on a small server.

You ask, one at a time: who uses it day to day; what would have to be true for the owner to call it ready; whether "a small server" is a requirement or a guess; and how the project will be licensed and reviewed. The owner answers that members borrow tools and volunteers run the counter; that it is ready when a library can run its catalogue, reservations and returns on it; that a volunteer must be able to host it on one small server; and that it is open source under the MIT license, with no other reviewers.

The playback you present:

> - **Product statement:** Lendwell is booking software for community tool libraries. Members see what is available and reserve it; volunteers handle pick-ups and returns from one list. It should exist because most tool libraries run on a spreadsheet and a shared inbox, which double-books popular tools. It is built for lending physical items whose condition changes, not for booking rooms or appointments.
> - **What `v1.0.0` means:** a library with one branch runs its catalogue, reservations and returns on Lendwell, installed by a volunteer from the published guide.
> - **Constraints:** fixed: a volunteer can host it on one small server, as the owner requires. Open: "a web app" is a proposal, and the language, framework and database are open.
> - **Distribution and license:** open source under MIT. The owner is the only reviewer, so pull requests need no approvals.
> - **Non-goals:** payments and deposits; libraries with more than one branch.

The owner replies "Yes, that's it." You add the playback to `scaffold/session/brief.md`, and those words, verbatim, under `## Confirmation`, then commit and push.
