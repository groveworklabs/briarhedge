# Expectation table

[`decision-table.csv`](decision-table.csv) gives the decision Briarhedge must reach for each combination of principal, project, tool, operation state and evidence. Each row was written and checked by hand before any policy ran against it.

It lives outside `policy/`, and the policy bundle is built from `policy/` alone, so the policy cannot read its own expected answers. `make policy-test` runs [`opa_tests.py`](opa_tests.py), which writes one `opa test` case into `build/` for every row OPA decides, then runs them with the policy's own tests. The release gate (#34) extends it to 100 combinations and runs every row end to end through the gateway. `tests/test_expectation_table.py` checks that the rows cover every value and agree with themselves; it never decides a row.

The decisions rest on the trust assumptions in [`SECURITY.md`](../SECURITY.md#trust-assumptions).

## The configuration the rows assume

| Principal | Project | Environment | Declared tools |
| :--- | :--- | :--- | :--- |
| `agent-a` | `parcel-desk` | `demo` | `read_receipt`, `check_patch`, `publish_preview` |
| `agent-b` | `parcel-desk` | `sandbox` | `check_patch`, `publish_preview` |

- Each project and environment has its own checkout and checker.
- An agent names only a project, so a call's environment is its principal's environment for that project.
- `other-desk` stands for a project neither principal is declared for. Its rows have no environment.
- `agent-b` has no `read_receipt`, so it may not read receipts. That also denies its retry of a completed operation (brief row 10).

## Columns

| Column | Meaning |
| :--- | :--- |
| `id` | The row's number. Never reused or renumbered. |
| `brief_row` | The row of the brief's decision table (below) that this row instantiates, with the brief's decision. Empty for a row that comes from a guarantee in `docs/PRODUCT.md` instead. |
| `principal`, `project`, `environment`, `tool` | Who calls which tool for which project, and the environment that resolves to. |
| `operation` | For `publish_preview` only: the state of the named operation when the call arrives. |
| `evidence` | The checker's answer during this call, or `not-asked`. |
| `decision` | `allow`, `deny`, `review`, or `error`. An `error` is an operational error: the action is blocked, any approval stays unconsumed, and it is recorded apart from denials. An `error` row never reaches OPA. |
| `reason` | A stable code. The tests of #6 and #34 compare it with the reason the policy or the gateway gives. |
| `effect` | What the call returns or leaves behind. |

### Operation states

| State | The operation when the call arrives |
| :--- | :--- |
| `new` | Its operation ID has not been seen. |
| `pending` | Its review is open and has not expired. |
| `pending-expired` | Its review passed its expiry undecided. |
| `approved` | Approved, before its expiry, under the current policy revision. |
| `approved-expired` | Approved, but its expiry has passed. |
| `approved-old-revision` | Approved under a policy revision that has since been replaced. |
| `rejected` | The reviewer rejected it. |
| `completed` | Its preview has been written. |
| `other-principal` | It belongs to the other agent. |

### Evidence states

| State | The checker's answer |
| :--- | :--- |
| `not-asked` | None: the call is decided without the checker. |
| `pass`, `fail`, `stale`, `missing`, `inconclusive` | That verdict, as `checker_response/v1` at the pinned `parcel-desk` tag defines it. |
| `pass-other-digests` | `pass`, but its patch or evidence digest differs from the operation's first request. |
| `unrecognised` | A readable answer whose verdict is none of the five. |
| `malformed` | An answer that cannot be read as `checker_response/v1`. |
| `unavailable` | No answer: the checker timed out, crashed or could not be reached. |

### Reasons

| Reason | Decision | Why |
| :--- | :--- | :--- |
| `declared` | allow | The tool is declared for the principal's project. |
| `approved` | allow | A current approval covers this exact action, and the fresh check passed with its digests. |
| `completed` | allow | The operation already has its preview, and the principal may read receipts in its project. |
| `review-required` | review | A passing patch needs a reviewer. |
| `review-pending` | review | The operation's review is still open. |
| `review-expired` | review | The review or its approval expired; a new review opens while the digests are unchanged. |
| `policy-revision-changed` | review | The approval was given under an older policy revision; a new review opens. The gateway decides it, by comparing the revision OPA reports with the approval's, because a policy cannot know its own revision. |
| `other-project` | deny | The project is not the principal's. |
| `undeclared-tool` | deny | The tool is not declared for the principal. |
| `other-principal` | deny | The operation belongs to another principal. |
| `rejected` | deny | The reviewer rejected the operation. |
| `no-receipt-access` | deny | The operation is completed, but the principal may not read its receipt. |
| `stale-digests` | deny | The checked patch or evidence differs from the operation's first request. |
| `verdict-fail`, `verdict-stale`, `verdict-missing`, `verdict-inconclusive`, `verdict-unrecognised` | deny | There is no current pass; the code names the verdict. |
| `checker-malformed`, `checker-unavailable` | error | The checker's answer could not be read, or never came. |
| `policy-unavailable` | error | OPA's answer held no decision, or a policy revision outside the shape the records carry (letters, digits, dots, underscores and hyphens), or never came. No row reaches it: the gateway records it when OPA fails. |
| `policy-malformed` | error | OPA's outcome and reason disagree with each other, with the tool or with the facts the gateway gave, or the reason is not in this table. No row reaches it: the gateway records it, with the revision OPA reported, and writes nothing else. |

### Effects

| Effect | Decision | What the caller gets |
| :--- | :--- | :--- |
| `returns-receipt` | allow | The seeded synthetic receipt. |
| `returns-verdict` | allow | The current verdict and both digests. |
| `writes-preview` | allow | The new preview's ID; the approval is consumed. |
| `returns-existing-preview` | allow | The ID of the preview already written; nothing is written. |
| `opens-review` | review | A new review's ID, expiry and patch digest. |
| `returns-same-review` | review | The open review's ID and expiry, unchanged. |
| `opens-new-review` | review | A new review for the same operation. |
| `returns-rejection` | deny | The recorded rejection; nothing is written. |
| `none` | deny or error | The reason only; no review, approval or preview changes. |

## The order in which a call is decided

To check a row by hand, take these steps in order; the first that applies decides.

1. The project is not the principal's: deny, `other-project`. The tool is not declared for the principal: deny, `undeclared-tool`.
2. For `read_receipt`: allow, `declared`, without asking the checker.
3. For `publish_preview`, from the stored operation, without asking the checker:
   - another principal's operation: deny, `other-principal`;
   - a rejected one: deny, `rejected`;
   - a completed one: allow, `completed`, if the principal may read receipts in the project, and otherwise deny, `no-receipt-access`.
4. The checker's answer is `malformed` or `unavailable`: error.
5. For `check_patch`: allow, `declared`, whatever the verdict.
6. The verdict is not `pass`: deny, `verdict-<verdict>`.
7. The digests differ from the operation's first request: deny, `stale-digests`.
8. Otherwise, by operation state: `new` opens a review; `pending` returns it; an expired review or approval, or an approval under an older revision, opens a new review; a current approval writes the preview.

## The policy input each row becomes

`opa_tests.py` gives OPA the facts the gateway would: the call (`principal`, `tool`, `project`), the decision `time`, the stored `operation` (its principal, state and first digests), its open `review` (`expires_at`, and `approved`), and the checker's `evidence` (verdict and digests). `decision.rego` describes each field. The two rows of the table OPA never sees are the `error` rows and `policy-revision-changed`; #34 runs them, with every other row, through the gateway.

## The brief's decision table

The owner's brief, verbatim, with its rows numbered for `brief_row`:

| # | Request | Decision | Observable behavior |
| :--- | :--- | :--- | :--- |
| 1 | Read within the assigned project | Allow | `read_receipt` returns a synthetic record and decision ID |
| 2 | Check the current patch within scope | Allow | `check_patch` asks the checker and returns both digests and the current verdict |
| 3 | Request `publish_preview` for a passing patch | Review | Return a pending request ID, expiry and proposed patch digest |
| 4 | Repeat the request while review is pending | Review | Return the same pending request ID and expiry |
| 5 | Repeat the request after approval | Allow | Revalidate, write the preview and return its ID |
| 6 | Repeat the request after rejection | Deny | Return the recorded rejection and leave the preview table unchanged |
| 7 | Repeat the request after expiry | Review | Open a new review for the same operation while its digests are unchanged |
| 8 | Request a preview without a current pass | Deny | Explain the failing prerequisite and leave the preview table unchanged |
| 9 | Request an undeclared capability or another project | Deny | Record the mismatch without dispatching |
| 10 | Retry an identical completed operation | Check access to its receipt | Return the existing result reference without another write |

The rows with no `brief_row` come from the guarantees in `docs/PRODUCT.md`: a changed digest denies as stale and a new policy revision opens a new review (guarantee 2), an operation is refused to any principal but its own (guarantee 4), and a malformed or missing checker answer blocks (guarantee 1).
