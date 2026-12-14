# Scaffold First Session Implementation Plan

> **Note, after execution:** rulings made while executing this plan changed some details, among them the first-session workflow's guards and trigger, the names of the agent-guide fixtures, and the commands and records added after review. The design, `scaffold/dev/specs/2026-12-09-first-session-design.md`, is the current reference; this plan is kept as written.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Scaffold template: a staged playbook, deliverable specs, an idempotent GitHub setup tool and a readiness check that together take a new repository from a brief idea to "ready for feature work".

**Architecture:** Everything Scaffold-specific lives under `scaffold/` and is deleted by the tool's own `finish` command; stack-neutral files that every project keeps sit at their final paths. The tool is a small Python package (`scaffold/firstsession/`) that talks to GitHub only through `gh api`, with one module per responsibility: client, manifest, state, desired state, apply, render, check, lifecycle. Tests and a fake GitHub live in `scaffold/dev/`, which `init` removes from every instance.

**Tech Stack:** Python 3.11+ standard library (`tomllib`, `unittest`, `argparse`, `subprocess`), GitHub CLI (`gh api`, REST only), GitHub Actions, Markdown.

**Spec:** `scaffold/dev/specs/2026-12-09-first-session-design.md`. Read it before any task; section numbers below (§) refer to it.

## Global Constraints

- Python 3.11 or later, standard library only. No third-party packages, in the tool or in its tests.
- The tool reaches GitHub only by running `gh api`, and only REST endpoints under `repos/{owner}/{repo}`.
- The tool never merges, approves, force-pushes, closes or deletes anything on GitHub.
- An unverified item is never counted as a pass. A confirmed item is reported as confirmed, never as verified.
- Nothing stack-specific anywhere in the template: no language CI, linter configuration, build files, container files or product code.
- Scaffold's own development files live in `scaffold/dev/`. The template's root `docs/` directory stays absent.
- Names that must agree everywhere: workflow jobs `PR Conventions` and `Secret scan`; ruleset `Protect main`; milestone `v1.0.0`; labels `epic` and `area:<name>`; the area `devops` always exists.
- Marker syntax: `<!-- scaffold:write <spec-file>#<anchor> -->` for a section the agent must write; `<!-- scaffold:banner -->` … `<!-- scaffold:banner-end -->` around the first-session banner; `<!-- scaffold:template-readme -->` in Scaffold's own README.
- Actions are pinned to a full 40-character commit SHA followed by `# vX.Y.Z`. Every workflow declares `permissions`.
- GitHub API behavior, action SHAs, tool versions and checksums are looked up or probed, never recalled. If a lookup is impossible, stop and ask the owner. Do not invent a value.
- Conventional Commit subjects. End commit messages with the attribution lines your session specifies. Push after every commit; the container is ephemeral.
- Writes to the owner's GitHub account (issues, labels, settings, rulesets, pull requests, new repositories) happen only in steps marked **Owner-gated**, after the owner says yes in the conversation. Tests use the fake GitHub.
- Run all tests with `scaffold/dev/run-tests`. One module: `cd scaffold && python3 -m unittest dev.tests.<module> -v`.

## Refinements to the design made while planning

These tighten the approved design without changing its intent. The spec is updated in the same commit as this plan.

1. The banner marker is exempt from the readiness check. `finish` removes it and aborts if any marker is left afterwards (§8.6).
2. A `record` command stores gate approvals, owner confirmations and the docs PR number (§9.2).
3. `CODEOWNERS`, the PR template, the bug report and the issue-template `config.yml` live in `scaffold/templates/` until rendered. Only `feature_request.yml` sits at its final path (§10).
4. The scaffold sub-issue's required coverage (§8.3) is enforced by ten named `gates` fields in the manifest.
5. `finish` makes two commits, so a refused workflow-file deletion can be dropped with one git command (§7, Stage 8).
6. `init` requires the default branch to be `main`, which the shipped workflows and the `baas.to` conventions assume.
7. The two gate approvals are checked items, `P-GATE-1` and `P-GATE-2`, alongside the deliverables in §6.
8. CodeQL analyses only workflow files in the template. The tool's own Python is not analysed, because that language would have no code left in an instance after `finish`.
9. CodeQL is advisory in the first session: it runs on every pull request but is not a required check. Whether to require it is decided by the scaffold sub-issue, once the project's languages are in the matrix (§12, left to the builder).

## Review Focus

Conditions the spec implies but does not spell out. Each has a test in the task that owns the code.

1. **`gh` or the network fails partway through `apply`** (not a refusal). Progress so far is kept, and a re-run finishes without creating duplicates. → Task 6.
2. **Manifest text contains quotes, backticks, pipes or non-ASCII characters.** Titles and bodies reach GitHub and `ROADMAP.md` unchanged. → Tasks 2, 6, 8.
3. **The default branch is not `main`.** `init` says so and stops before changing anything. → Task 11.
4. **`finish` is run with uncommitted changes, or while an item is failing or unconfirmed.** It refuses and deletes nothing. → Task 11.
5. **Documents that look complete but are not:** a required heading inside a fenced code block, a heading with no content under it, or a pull request that shares an issue's title. None is accepted. → Tasks 6, 9.

## At a glance

| # | Task | Produces | Proven by |
| :--- | :--- | :--- | :--- |
| 1 | Template skeleton | Root files, hygiene base, the four workflows | 8 text-level tests. The workflows themselves first run when a pull request exists (Task 17) |
| 2 | GitHub client | `gh api` client and a fake GitHub | 15 tests |
| 3 | Manifest | Roadmap manifest model and validation | 4 tests covering 10 invalid cases |
| 4 | State and registry | Session state, the 35 deliverable IDs, `DELIVERABLES.md`, `record` | 9 tests |
| 5 | Desired state | Labels, issue bodies, the ruleset payload | 5 tests with exact text |
| 6 | Apply, issues | `plan` and `apply` for labels, milestone, issues, links | 11 tests, including resume and no duplicates |
| 7 | Apply, settings | Ruleset, merge and security settings; instructions for the owner | 12 tests |
| 8 | Render | `ROADMAP.md` and six templates | 12 tests, including a golden roadmap |
| 9 | Check, files | The 20 file items | 22 tests, plus a run against `baas.to`'s real documents |
| 10 | Check, GitHub | The 15 process and GitHub items, the report, `check` | 15 tests |
| 11 | Lifecycle | `init` and `finish` | 11 tests on real git repositories |
| 12 | Specs | Eight deliverable specs | 8 tests that keep specs and tool in step, plus a read-through |
| 13 | Playbook | The playbook and Scaffold's README | 7 tests |
| 14 | End to end | A scripted first session; the rehearsal harness | 2 tests through the real entry point |
| 15 | Rehearsal 1 | A fresh agent runs the playbook on the `baas.to` seed | Six stated criteria |
| 16 | Rehearsal 2 | A fresh agent starts from a one-line prompt | Five stated criteria |
| 17 | Wrap-up | Findings, and three decisions for the owner | — |

Tasks 1–14 change only files in this repository and are tested against a fake GitHub. Nothing is written to the owner's GitHub account before Task 17, and there only on the owner's say-so.

## File Structure

```
AGENTS.md  CLAUDE.md  README.md                  root files of the template (Tasks 1, 13)
.editorconfig  .gitattributes  .gitignore        hygiene base (Task 1)
.github/
  copilot-instructions.md  dependabot.yml        (Task 1)
  ISSUE_TEMPLATE/feature_request.yml             (Task 1)
  workflows/pr-conventions.yml  secret-scan.yml  codeql.yml  first-session.yml   (Task 1)
scaffold/
  first-session                executable entry point (Task 4)
  PLAYBOOK.md                  staged process (Task 13)
  DELIVERABLES.md              the contract, one row per ID (Task 4)
  specs/                       brief, research, product, adr, roadmap, agents, documents, pr (Task 12)
  templates/                   CONTRIBUTING.md, SECURITY.md, PULL_REQUEST_TEMPLATE.md, CODEOWNERS,
                               ISSUE_TEMPLATE/{config,bug_report}.yml, protect-main.json (Task 8);
                               shipped.sha256 (Task 1)
  firstsession/
    cli.py           argument parsing, dispatch, exit codes (Tasks 4, 7, 8, 10, 11)
    paths.py         every path the tool uses (Task 4)
    github.py        gh api client (Task 2)
    manifest.py      roadmap manifest model and validation (Task 3)
    state.py         repo identity, lock, approvals, unavailable (Task 4)
    deliverables.py  registry of IDs (Task 4)
    desired.py       what GitHub should look like (Task 5)
    apply.py         plan and apply (Tasks 6, 7)
    render.py        ROADMAP.md and rendered templates (Task 8)
    sections.py      required-section recognition (Task 9)
    markers.py       markers, banner, fixed chunks (Task 9)
    check_files.py   F- items (Task 9)
    check_github.py  P- and G- items (Task 10)
    check.py         run, overlay, exit code (Task 10)
    report.py        text and markdown output (Task 10)
    git.py           the few git calls the tool makes (Task 11)
    lifecycle.py     init and finish (Task 11)
  dev/
    README.md  run-tests  rehearse               (Tasks 1, 13, 14)
    fake_github.py  fakegh/gh                    (Task 2)
    tests/  tests/fixtures/                      (every task)
    rehearsals/                                  (Tasks 15, 16)
    specs/  plans/                               design and this plan
```

---

### Task 1: Template skeleton and shipped files

Done first because pushing workflow files shows at once whether this session's credential may change `.github/workflows/`.

**Files:**
- Create: `AGENTS.md`, `CLAUDE.md`, `.editorconfig`, `.gitattributes`, `.gitignore`, `.github/copilot-instructions.md`, `.github/dependabot.yml`, `.github/ISSUE_TEMPLATE/feature_request.yml`, `.github/workflows/pr-conventions.yml`, `.github/workflows/secret-scan.yml`, `.github/workflows/codeql.yml`, `.github/workflows/first-session.yml`, `scaffold/templates/shipped.sha256`, `scaffold/firstsession/__init__.py`, `scaffold/dev/__init__.py`, `scaffold/dev/tests/__init__.py`, `scaffold/dev/run-tests`, `scaffold/dev/README.md`
- Modify: `README.md` (add the marker line only; full text is Task 13)
- Test: `scaffold/dev/tests/test_shipped_files.py`

**Interfaces:**
- Produces: the job names `PR Conventions` and `Secret scan`; `scaffold/templates/shipped.sha256` with lines `<sha256>  <path>` for exactly `.github/workflows/pr-conventions.yml`, `.github/workflows/secret-scan.yml`, `.github/workflows/codeql.yml`, `.github/dependabot.yml`, `.github/ISSUE_TEMPLATE/feature_request.yml`; `scaffold/dev/run-tests`.

- [ ] **Step 1: Look up the pinned versions**

```bash
for r in actions/checkout github/codeql-action gitleaks/gitleaks; do
  echo "== $r"; git ls-remote --tags "https://github.com/$r" \
    | grep -E 'refs/tags/v[0-9]+\.[0-9]+\.[0-9]+(\^\{\})?$' | sort -t/ -k3 -V | tail -4
done
```

Take the newest `vX.Y.Z` of each. Where a `^{}` line exists for that tag, its SHA is the commit to pin; otherwise use the tag's own SHA. For gitleaks, fetch `https://github.com/gitleaks/gitleaks/releases/download/v<version>/gitleaks_<version>_checksums.txt` and take the SHA-256 for `gitleaks_<version>_linux_x64.tar.gz`. If that file cannot be fetched from this environment, stop and ask the owner for the checksum.

- [ ] **Step 2: Write the failing tests**

```python
ROOT = Path(__file__).resolve().parents[3]
WF = ROOT / ".github/workflows"

def heredocs(text):                      # python bodies of `python3 - <<'PY'` blocks
    return [textwrap.dedent(b) for b in re.findall(r"python3 - <<'PY'\n(.*?)\n\s*PY\n", text, re.S)]

def verdict(script, **env):              # True if the script exits 0
    return subprocess.run([sys.executable, "-c", script], env={**os.environ, **env},
                          capture_output=True).returncode == 0

class ShippedFiles(unittest.TestCase):
    def test_actions_are_pinned_to_commit_shas(self):
        for wf in WF.glob("*.yml"):
            for line in wf.read_text().splitlines():
                if "uses:" in line:
                    self.assertRegex(line, r"uses: [\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$", wf.name)

    def test_every_workflow_declares_permissions(self):
        for wf in WF.glob("*.yml"):
            self.assertRegex(wf.read_text(), r"(?m)^permissions:", wf.name)

    def test_pr_conventions_titles(self):
        title_script, _ = heredocs((WF / "pr-conventions.yml").read_text())
        for ok in ["feat(ingest): add x", "docs: establish product spec", "feat(api)!: drop v0"]:
            self.assertTrue(verdict(title_script, PR_TITLE=ok), ok)
        for bad in ["Add stuff", "feat(Ingest): x", "release: v1", "feat:x"]:
            self.assertFalse(verdict(title_script, PR_TITLE=bad), bad)

    def test_pr_conventions_branches(self):
        _, branch_script = heredocs((WF / "pr-conventions.yml").read_text())
        for ok in ["feat/8-stripe-adapter", "docs/product-roadmap", "release/v0.1.0",
                   "dependabot/github_actions/actions/checkout-7"]:
            self.assertTrue(verdict(branch_script, HEAD_REF=ok), ok)
        for bad in ["claude/focused-goodall-ubvycr", "Feat/x", "build/x", "feat/", "main"]:
            self.assertFalse(verdict(branch_script, HEAD_REF=bad), bad)

    def test_required_check_names_exist_as_jobs(self):
        self.assertIn("name: PR Conventions", (WF / "pr-conventions.yml").read_text())
        self.assertIn("name: Secret scan", (WF / "secret-scan.yml").read_text())

    def test_first_session_jobs_are_guarded(self):
        text = (WF / "first-session.yml").read_text()
        self.assertIn("!github.event.repository.is_template", text)
        self.assertRegex(text, r"if: \$\{\{ github\.event\.repository\.is_template \}\}")

    def test_shipped_hashes_match(self):
        lines = (ROOT / "scaffold/templates/shipped.sha256").read_text().splitlines()
        self.assertEqual(sorted(l.split("  ")[1] for l in lines), sorted([
            ".github/workflows/pr-conventions.yml", ".github/workflows/secret-scan.yml",
            ".github/workflows/codeql.yml", ".github/dependabot.yml",
            ".github/ISSUE_TEMPLATE/feature_request.yml"]))
        for line in lines:
            digest, path = line.split("  ")
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest, path)

    def test_banner_and_template_marker(self):
        self.assertTrue((ROOT / "AGENTS.md").read_text().startswith("<!-- scaffold:banner -->\n"))
        self.assertIn("<!-- scaffold:banner-end -->", (ROOT / "AGENTS.md").read_text())
        self.assertIn("<!-- scaffold:template-readme -->", (ROOT / "README.md").read_text())
        self.assertIn("@AGENTS.md", (ROOT / "CLAUDE.md").read_text().splitlines())
```

- [ ] **Step 3: Create `scaffold/dev/run-tests`** (executable)

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -m unittest discover -s dev/tests -t . "$@"
```

Run: `scaffold/dev/run-tests` — Expected: FAIL (files missing).

- [ ] **Step 4: Write the root files**

`AGENTS.md`:

```markdown
<!-- scaffold:banner -->
# First session pending

This repository was created from the Scaffold template and has not completed its first session. Nothing here describes a product yet.

- **To start or continue the project:** read `scaffold/PLAYBOOK.md` and follow it from the stage it points you to. Do not write product code during the first session.
- **To work on the Scaffold template itself** (only if the owner asked for that): read `scaffold/dev/README.md` instead.
<!-- scaffold:banner-end -->
```

`CLAUDE.md`: the single line `@AGENTS.md`.

`.github/copilot-instructions.md`:

```markdown
Follow `AGENTS.md` at the repository root. It is the canonical guide for every coding agent in this repository.

<!-- scaffold:write agents.md#copilot-quick-reference -->
```

`README.md`: insert `<!-- scaffold:template-readme -->` as the first line; leave the rest.

`.editorconfig`: `root = true`; `[*]` with `charset = utf-8`, `end_of_line = lf`, `insert_final_newline = true`, `trim_trailing_whitespace = true`, `indent_style = space`, `indent_size = 2`; `[Makefile]` with `indent_style = tab`; `[*.md]` with `trim_trailing_whitespace = false`.

`.gitattributes`: `* text=auto eol=lf`, then `*.sh`, `*.yml`, `*.yaml`, `*.json`, `*.md` each `text eol=lf`.

`.gitignore`: three commented groups only. Environments and local secrets (`.env`, `.env.*`, `!.env.example`, `.envrc`); IDE and OS (`.DS_Store`, `Thumbs.db`, `.idea/`, `.vscode/`, `*.swp`, `*.swo`); scratch (`tmp/`).

`.github/dependabot.yml`: version 2; one `github-actions` update for `/`, weekly, label `area:devops`, commit-message prefix `ci`.

`.github/ISSUE_TEMPLATE/feature_request.yml`: name `Feature Request`; description `Propose a new capability or an enhancement`; labels `["enhancement"]`; three textareas with ids `problem` (label `Problem / Use Case`, required), `proposal` (label `Proposed Solution`, required), `acceptance` (label `Acceptance Criteria`, placeholder of two `- [ ]` lines).

`scaffold/dev/README.md`: a stub for now with one section, "Running the tests", naming `scaffold/dev/run-tests`.

- [ ] **Step 5: Write the workflows**

`pr-conventions.yml`: copy byte-for-byte from `edward-sf/baas.to` at commit `a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e` (`git clone https://github.com/edward-sf/baas.to` into the scratchpad, then `git show a86c41f0:.github/workflows/pr-conventions.yml`).

`secret-scan.yml`:

```yaml
name: Secret scan

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}

jobs:
  secret-scan:
    name: Secret scan
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@<SHA> # v<X.Y.Z>
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Install gitleaks (verified SHA-256)
        env:
          GITLEAKS_VERSION: "<version>"
          GITLEAKS_SHA256: "<sha256>"
        run: |
          set -euo pipefail
          mkdir -p "$RUNNER_TEMP/bin"
          curl -sSfL -o "$RUNNER_TEMP/gitleaks.tar.gz" \
            "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
          echo "${GITLEAKS_SHA256}  ${RUNNER_TEMP}/gitleaks.tar.gz" | sha256sum -c -
          tar -xz -C "$RUNNER_TEMP/bin" -f "$RUNNER_TEMP/gitleaks.tar.gz" gitleaks
          echo "$RUNNER_TEMP/bin" >> "$GITHUB_PATH"

      - name: Scan the full history for secrets
        run: gitleaks git --redact --no-banner --verbose .
```

`codeql.yml`: name `CodeQL`; triggers `push` and `pull_request` on `main`, `schedule` cron `"0 6 * * 1"`, `workflow_dispatch`; top-level `permissions: contents: read`; the same `concurrency` block; one job `analyze` named `Analyze (${{ matrix.language }})` with job permissions `actions: read`, `contents: read`, `security-events: write`; `strategy.fail-fast: false`; `matrix.language: [actions]` preceded by the comment `# The scaffold sub-issue adds the project's languages here.`; steps: checkout (`persist-credentials: false`), `github/codeql-action/init` with `languages: ${{ matrix.language }}` and `build-mode: none`, `github/codeql-action/analyze` with `category: "/language:${{ matrix.language }}"`.

`first-session.yml`:

```yaml
name: First session

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}

jobs:
  readiness:
    name: First-session readiness
    if: ${{ github.event_name == 'pull_request' && !github.event.repository.is_template && github.actor != 'dependabot[bot]' }}
    runs-on: ubuntu-latest
    permissions:
      contents: read
      issues: read
      pull-requests: read
    steps:
      - name: Checkout repository
        uses: actions/checkout@<SHA> # v<X.Y.Z>
        with:
          persist-credentials: false
      - name: Run the readiness check
        env:
          GH_TOKEN: ${{ github.token }}
          PR_NUMBER: ${{ github.event.pull_request.number }}
        run: |
          if [ ! -f scaffold/first-session ]; then
            echo "The first session has finished. This workflow can be deleted."
            exit 0
          fi
          python3 scaffold/first-session check --pr "$PR_NUMBER"

  tool-tests:
    name: Tool tests
    if: ${{ github.event.repository.is_template }}
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@<SHA> # v<X.Y.Z>
        with:
          persist-credentials: false
      - name: Run the tool's tests
        run: scaffold/dev/run-tests
```

- [ ] **Step 6: Generate `scaffold/templates/shipped.sha256`**

```bash
sha256sum .github/workflows/pr-conventions.yml .github/workflows/secret-scan.yml \
  .github/workflows/codeql.yml .github/dependabot.yml \
  .github/ISSUE_TEMPLATE/feature_request.yml > scaffold/templates/shipped.sha256
```

- [ ] **Step 7: Run the tests**

Run: `scaffold/dev/run-tests` — Expected: 8 tests, OK.

- [ ] **Step 8: Commit and push**

```bash
git add -A && git commit -m "feat(template): add root files, hygiene base and shipped workflows" && git push
```

If the push is refused because the commit changes workflow files, stop and tell the owner: this credential cannot push workflow changes, so the workflows need to be pushed by the owner or the credential needs that permission. Record the outcome either way in `scaffold/dev/README.md` under "What this credential could do".

---

### Task 2: GitHub client and fake GitHub

**Files:**
- Create: `scaffold/firstsession/github.py`, `scaffold/dev/fake_github.py`, `scaffold/dev/fakegh/gh`
- Test: `scaffold/dev/tests/test_github.py`, `scaffold/dev/tests/test_fake_github.py`

**Interfaces:**
- Produces:

```python
# firstsession/github.py
Runner = Callable[[list[str], str | None], tuple[int, str, str]]   # (argv, stdin) -> (returncode, stdout, stderr)
class GhMissing(Exception): ...        # gh is not installed
class GhError(Exception): ...          # gh ran but returned no HTTP response (network, auth)
@dataclass(frozen=True)
class Response:
    status: int
    data: Any                          # parsed JSON, None for an empty body
    ok: bool        # property: 200 <= status < 300
    refused: bool   # property: status in (401, 403)
    message: str    # property: data["message"] when data is a dict that has it, else ""
def run_gh(argv: list[str], stdin: str | None) -> tuple[int, str, str]
class GitHub:
    def __init__(self, owner: str, repo: str, runner: Runner = run_gh)
    def request(self, method: str, path: str, body: dict | None = None) -> Response
    def get_all(self, path: str, params: dict[str, str] | None = None) -> Response

# dev/fake_github.py
class FakeGitHub:
    def __init__(self, owner="octo", repo="demo", *, private=False, is_template=False,
                 admin=True, paid_security=False, default_branch="main", has_issues=True)
    refuse: set[tuple[str, str]]       # (METHOD, path prefix) answered 403 "Resource not accessible by integration"
    fail_after: dict[tuple[str, str], int]   # (METHOD, path prefix) -> raise GhError once that many calls succeeded
    calls: list[tuple[str, str, dict | None]]
    issues: dict[int, dict]; labels: dict[str, dict]; milestones: dict[int, dict]
    sub_issues: dict[int, list[int]]   # epic number -> sub-issue numbers, in link order
    rulesets: dict[int, dict]; repo_settings: dict; pulls: dict[int, dict]   # a pull has "head": {"ref", "sha"}
    admin: bool; private: bool         # may be changed after construction
    vulnerability_alerts: bool; private_vulnerability_reporting: bool
    def add_pull(self, number: int, title: str, head_ref: str, state: str = "open", milestone: int | None = None) -> None
    def handle(self, method: str, path: str, body: dict | None) -> tuple[int, Any]
    def runner(self, argv: list[str], stdin: str | None) -> tuple[int, str, str]
    def dump(self) -> dict
    @classmethod
    def load(cls, data: dict) -> "FakeGitHub"
```

`path` is relative to `repos/{owner}/{repo}/`; the empty string is the repository itself. The argv is exactly `["gh", "api", "--include", "--method", METHOD, "repos/{owner}/{repo}[/path]"]`, plus `["--input", "-"]` and the JSON body on stdin when `body` is given. `gh api --include` prints `HTTP/1.1 <code> <text>`, the headers, a blank line, then the body, and exits 1 on an error status while still printing the response; this was observed against `edward-sf/Scaffold` on 2026-12-09.

The fake answers these, all under `repos/{owner}/{repo}`: `GET`/`PATCH ""`; `labels` GET/POST and `labels/{name}` PATCH; `milestones` GET/POST and `milestones/{n}` PATCH; `issues` GET (honouring `milestone`, `state`, `per_page`, `page`; pull requests appear with a `pull_request` key) and POST; `issues/{n}` GET/PATCH; `issues/{n}/sub_issues` GET/POST (body `{"sub_issue_id": <issue id>}`); `rulesets` GET/POST; `rulesets/{id}` GET/PUT; `vulnerability-alerts` GET (204 on, 404 off) and PUT; `automated-security-fixes` PUT; `private-vulnerability-reporting` GET/PUT; `code-scanning/alerts` GET; `pulls/{n}` GET. Issue ids are `1000 + number`. With `admin=False`, `GET ""` returns `None` for the merge-setting fields and for `security_and_analysis`. With `private=True, paid_security=False`, a `PATCH ""` that enables secret scanning returns 422 with message `Secret scanning is not available for this repository.`, and `GET code-scanning/alerts` returns 403 with message `Code Security must be enabled for this repository to use code scanning.`. Any other method or path returns 404. A `refuse` prefix matches any path that starts with it, so `("GET", "")` refuses every read. `runner` calls `self.handle`, so a test may replace `handle`.

`scaffold/dev/fakegh/gh` is an executable Python script: it accepts `api --include --method M <path> [--input -]`, puts `scaffold/` on `sys.path`, loads a `FakeGitHub` from the JSON file named by `$FAKE_GH_STATE`, calls `runner`, saves the state back and prints what `runner` returned. Any other invocation exits 2.

- [ ] **Step 1: Write the failing tests**

```python
class Client(unittest.TestCase):
    def test_request_builds_the_gh_call_and_sends_json_on_stdin(self):
        seen = []
        def runner(argv, stdin):
            seen.append((argv, stdin))
            return 0, 'HTTP/1.1 201 Created\nX-A: b\n\n{"number": 7}', ""
        title = 'A `b` "c" | é'
        r = GitHub("octo", "demo", runner).request("POST", "issues", {"title": title})
        self.assertEqual(seen[0][0], ["gh", "api", "--include", "--method", "POST",
                                      "repos/octo/demo/issues", "--input", "-"])
        self.assertEqual(json.loads(seen[0][1]), {"title": title})
        self.assertEqual((r.status, r.data, r.ok), (201, {"number": 7}, True))

    def test_empty_path_is_the_repository(self):
        seen = []
        GitHub("octo", "demo", lambda a, s: (seen.append(a), (0, "HTTP/1.1 200 OK\n\n{}", ""))[1]).request("GET", "")
        self.assertEqual(seen[0], ["gh", "api", "--include", "--method", "GET", "repos/octo/demo"])

    def test_error_status_is_returned_not_raised(self):
        r = GitHub("octo", "demo", lambda a, s: (1, 'HTTP/1.1 403 Forbidden\n\n{"message":"nope"}', "gh: nope")).request("GET", "x")
        self.assertEqual((r.status, r.ok, r.refused, r.message), (403, False, True, "nope"))

    def test_empty_body_is_none(self):
        r = GitHub("octo", "demo", lambda a, s: (0, "HTTP/1.1 204 No Content\n\n", "")).request("GET", "x")
        self.assertEqual((r.status, r.data), (204, None))

    def test_no_http_response_raises_gh_error(self):
        with self.assertRaisesRegex(GhError, "connection reset"):
            GitHub("octo", "demo", lambda a, s: (1, "", "connection reset")).request("GET", "x")

    def test_missing_gh_raises(self):
        def runner(a, s): raise FileNotFoundError("gh")
        with self.assertRaises(GhMissing):
            GitHub("octo", "demo", runner).request("GET", "x")

    def test_get_all_pages_until_a_short_page(self):
        fake = FakeGitHub()
        for i in range(150):
            fake.handle("POST", "labels", {"name": f"l{i}", "description": "", "color": "ffffff"})
        r = GitHub("octo", "demo", fake.runner).get_all("labels")
        self.assertEqual(len(r.data), 150)
        self.assertEqual([p for m, p, b in fake.calls if m == "GET"],
                         ["labels?per_page=100&page=1", "labels?per_page=100&page=2"])

    def test_get_all_returns_the_first_error(self):
        fake = FakeGitHub(); fake.refuse.add(("GET", "labels"))
        self.assertEqual(GitHub("octo", "demo", fake.runner).get_all("labels").status, 403)

class Fake(unittest.TestCase):
    def test_issues_get_sequential_numbers_and_ids(self):
        f = FakeGitHub()
        self.assertEqual(f.handle("POST", "issues", {"title": "a"})[1]["number"], 1)
        s, d = f.handle("POST", "issues", {"title": "b"})
        self.assertEqual((s, d["number"], d["id"]), (201, 2, 1002))

    def test_sub_issue_links_by_id(self):
        f = FakeGitHub(); f.handle("POST", "issues", {"title": "epic"}); f.handle("POST", "issues", {"title": "sub"})
        self.assertEqual(f.handle("POST", "issues/1/sub_issues", {"sub_issue_id": 1002})[0], 201)
        self.assertEqual([i["number"] for i in f.handle("GET", "issues/1/sub_issues", None)[1]], [2])

    def test_pull_requests_appear_in_the_issue_listing(self):
        f = FakeGitHub(); f.handle("POST", "milestones", {"title": "v1.0.0", "description": "d"})
        f.add_pull(9, "Reserve a tool", "docs/x", milestone=1)
        self.assertIn("pull_request", f.handle("GET", "issues?milestone=1&state=all&per_page=100&page=1", None)[1][0])

    def test_non_admin_cannot_see_settings(self):
        d = FakeGitHub(admin=False).handle("GET", "", None)[1]
        self.assertIsNone(d["allow_squash_merge"]); self.assertIsNone(d["security_and_analysis"])

    def test_private_repo_without_paid_security(self):
        f = FakeGitHub(private=True)
        s, d = f.handle("PATCH", "", {"security_and_analysis": {"secret_scanning": {"status": "enabled"}}})
        self.assertEqual((s, d["message"]), (422, "Secret scanning is not available for this repository."))
        self.assertEqual(f.handle("GET", "code-scanning/alerts?per_page=1", None)[0], 403)

    def test_dump_and_load_round_trip(self):
        f = FakeGitHub(); f.handle("POST", "issues", {"title": "a"})
        self.assertEqual(FakeGitHub.load(f.dump()).issues[1]["title"], "a")

    def test_shim_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            state = Path(d) / "s.json"; state.write_text(json.dumps(FakeGitHub().dump()))
            shim = Path(__file__).resolve().parents[1] / "fakegh/gh"
            out = subprocess.run([str(shim), "api", "--include", "--method", "POST", "repos/octo/demo/issues", "--input", "-"],
                                 input='{"title":"a"}', text=True, capture_output=True, env={**os.environ, "FAKE_GH_STATE": str(state)})
            self.assertTrue(out.stdout.startswith("HTTP/1.1 201"))
            self.assertEqual(FakeGitHub.load(json.loads(state.read_text())).issues[1]["title"], "a")
```

- [ ] **Step 2: Run to verify failure** — `cd scaffold && python3 -m unittest dev.tests.test_github dev.tests.test_fake_github -v` — Expected: ImportError.
- [ ] **Step 3: Implement `github.py`**, parsing the first line of stdout for the status and the text after the first blank line as the body.
- [ ] **Step 4: Implement `fake_github.py` and `fakegh/gh`** to the interface above.
- [ ] **Step 5: Run** — Expected: 15 tests, OK.
- [ ] **Step 6: Commit and push** — `git add -A && git commit -m "feat(tool): add gh api client and a fake GitHub for tests" && git push`

---

### Task 3: Roadmap manifest

**Files:**
- Create: `scaffold/firstsession/manifest.py`, `scaffold/dev/tests/fixtures/manifest.toml`
- Test: `scaffold/dev/tests/test_manifest.py`

**Interfaces:**
- Produces:

```python
SCAFFOLD_GATES = ("layout", "dev_environment", "ci", "dependency_audit", "code_scanning",
                  "generated_code", "workflow_hardening", "required_checks", "agent_docs", "secrets")
class ManifestError(Exception):
    problems: list[str]
@dataclass(frozen=True)
class Project: name: str; tagline: str; license: str; required_approvals: int
@dataclass(frozen=True)
class Area: name: str; description: str
@dataclass(frozen=True)
class Issue: key: str; title: str; areas: tuple[str, ...]; scope: str; acceptance: tuple[str, ...]; gates: dict[str, str] | None
@dataclass(frozen=True)
class Phase: version: str; name: str; goal: str; areas: tuple[str, ...]; exit_criteria: tuple[str, ...]; issues: tuple[Issue, ...]
@dataclass(frozen=True)
class Manifest:
    project: Project; milestone_description: str; areas: tuple[Area, ...]; phases: tuple[Phase, ...]
    release_checklist: tuple[str, ...]; horizons: tuple[str, ...]
def load(path: Path) -> Manifest          # raises ManifestError listing every problem found
```

The ten gates map to §8.3's list in order: layout; dev environment and task runner; CI; dependency audit and Dependabot; CodeQL or an alternative; generated-code drift; workflow hardening; required checks added to `Protect main`; agent docs updated; example environment file and no secrets.

Validation rules, each reported as `<location>: <problem>`. The problem text names the rule's subject in the words the tests look for (`devops`, `unknown area`, `scaffold`, the missing gate's name, `unique`, `v0.1.0`, `v1.0.0`, `acceptance`, `unknown key`, `required_approvals`, `horizons`):

| Location | Rule |
| :--- | :--- |
| `project` | `name`, `tagline`, `license` non-empty strings; `required_approvals` an integer 0–10, default 0 |
| `milestone.description` | non-empty |
| `areas` | at least one; `name` matches `^[a-z][a-z0-9-]*$` and is unique; `description` non-empty; an area named `devops` exists |
| `phases` | at least two; `version` matches `^v\d+\.\d+\.\d+$`; versions strictly increase; first is `v0.1.0`; last is `v1.0.0`; `name`, `goal` non-empty; `exit_criteria` and `issues` non-empty; `areas` non-empty and all defined |
| `phases[i].issues[j]` | `key` matches `^[a-z][a-z0-9-]*$` and is unique across the manifest; `title` non-empty, at most 256 characters, unique; `areas` non-empty and all defined; `scope` non-empty; `acceptance` non-empty unless the issue has `gates` |
| scaffold issue | `phases[0].issues[0].key` is `scaffold`; it has `gates` with exactly the ten keys, each non-empty; its `areas` include `devops`; no other issue has `gates` |
| `release.checklist`, `horizons.items` | each non-empty |
| anywhere | an unknown key is a problem |

- [ ] **Step 1: Write the fixture `scaffold/dev/tests/fixtures/manifest.toml`**

```toml
[project]
name = "Lendwell"
tagline = "Booking for community tool libraries."
license = "MIT"
required_approvals = 0

[milestone]
description = "General availability of Lendwell."

[[areas]]
name = "devops"
description = "CI, tooling and releases"

[[areas]]
name = "booking"
description = "Catalogue, reservations and returns"

[[phases]]
version = "v0.1.0"
name = "Foundation"
goal = "A member can reserve one tool."
areas = ["devops", "booking"]
exit_criteria = ["A reservation survives a restart."]

[[phases.issues]]
key = "scaffold"
title = "Scaffold the repository, dev environment and CI"
areas = ["devops"]
scope = "Lay out the project and its pipeline."

[phases.issues.gates]
layout = "The service builds and starts from a documented entry point."
dev_environment = "One command starts a local environment; lint, format, test and build targets exist."
ci = "CI runs a format check, lint, tests and a build on every PR and on main."
dependency_audit = "Dependencies are audited in CI and Dependabot covers the package ecosystem."
code_scanning = "CodeQL analyses the project's language."
generated_code = "Not applicable: nothing is generated."
workflow_hardening = "Workflows use least-privilege permissions and SHA-pinned actions."
required_checks = "The new CI checks are required by Protect main."
agent_docs = "AGENTS.md and CONTRIBUTING.md name the real verification commands."
secrets = "An example environment file exists and no secret is committed."

[[phases.issues]]
key = "reserve"
title = "Reserve a tool"
areas = ["booking"]
scope = "A member reserves an available tool for a date range."
acceptance = ["A reservation for an available tool succeeds.", "An overlapping reservation is rejected."]

[[phases]]
version = "v1.0.0"
name = "Release"
goal = "Lendwell is ready for a library to rely on."
areas = ["devops"]
exit_criteria = ["A fresh install follows the published guide without help."]

[[phases.issues]]
key = "release"
title = "Publish v1.0.0"
areas = ["devops"]
scope = "Tag and publish the release."
acceptance = ["The v1.0.0 release is published."]

[release]
checklist = ["No open P0 bugs."]

[horizons]
items = ["Multi-branch libraries."]
```

- [ ] **Step 2: Write the failing tests**

```python
FIX = Path(__file__).parent / "fixtures/manifest.toml"

def load_with(edit):                       # load the fixture after a text substitution
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "m.toml"; p.write_text(edit(FIX.read_text())); return load(p)

def problems(edit):
    try: load_with(edit)
    except ManifestError as e: return e.problems
    return []

class ManifestTests(unittest.TestCase):
    def test_loads_the_fixture(self):
        m = load(FIX)
        self.assertEqual((m.project.name, m.project.required_approvals), ("Lendwell", 0))
        self.assertEqual([p.version for p in m.phases], ["v0.1.0", "v1.0.0"])
        self.assertEqual([i.key for i in m.phases[0].issues], ["scaffold", "reserve"])
        self.assertEqual(tuple(m.phases[0].issues[0].gates), SCAFFOLD_GATES)
        self.assertEqual(m.phases[0].issues[1].acceptance[1], "An overlapping reservation is rejected.")
        self.assertEqual((m.release_checklist, m.horizons), (("No open P0 bugs.",), ("Multi-branch libraries.",)))

    def test_reports_every_problem_at_once(self):
        found = problems(lambda t: t.replace('name = "Lendwell"', 'name = ""').replace('"v1.0.0"', '"v0.9.0"'))
        self.assertTrue(any(p.startswith("project.name") for p in found))
        self.assertTrue(any("v1.0.0" in p for p in found))

    def test_rules(self):
        cases = {
            "devops": lambda t: t.replace('name = "devops"', 'name = "ops"'),
            "unknown area": lambda t: t.replace('areas = ["booking"]', 'areas = ["billing"]'),
            "scaffold": lambda t: t.replace('key = "scaffold"', 'key = "setup"'),
            "generated_code": lambda t: t.replace('generated_code = "Not applicable: nothing is generated."\n', ""),
            "unique": lambda t: t.replace('key = "release"', 'key = "reserve"'),
            "v0.1.0": lambda t: t.replace('version = "v0.1.0"', 'version = "v0.2.0"'),
            "acceptance": lambda t: t.replace('acceptance = ["The v1.0.0 release is published."]\n', ""),
            "unknown key": lambda t: t.replace('tagline =', 'tagline = "x"\nslogan ='),
            "required_approvals": lambda t: t.replace("required_approvals = 0", "required_approvals = 11"),
            "horizons": lambda t: t.replace('items = ["Multi-branch libraries."]', "items = []"),
        }
        for expected, edit in cases.items():
            with self.subTest(expected):
                self.assertTrue(any(expected in p for p in problems(edit)), problems(edit))

    def test_invalid_toml_is_one_problem(self):
        self.assertEqual(len(problems(lambda t: t + "\n[[")), 1)
```

- [ ] **Step 3: Run to verify failure** — `cd scaffold && python3 -m unittest dev.tests.test_manifest -v` — Expected: ImportError.
- [ ] **Step 4: Implement `manifest.py`.** Collect problems in a list while walking the parsed TOML and raise once at the end.
- [ ] **Step 5: Run** — Expected: 4 tests, OK.
- [ ] **Step 6: Commit and push** — `git commit -m "feat(tool): add the roadmap manifest model and validation"`

---

### Task 4: Paths, session state, deliverable registry and the CLI skeleton

**Files:**
- Create: `scaffold/first-session`, `scaffold/firstsession/paths.py`, `scaffold/firstsession/state.py`, `scaffold/firstsession/deliverables.py`, `scaffold/firstsession/cli.py`, `scaffold/DELIVERABLES.md`, `scaffold/dev/tests/helpers.py`
- Test: `scaffold/dev/tests/test_state.py`, `scaffold/dev/tests/test_cli_record.py`, `scaffold/dev/tests/test_deliverables.py`

**Interfaces:**
- Consumes: `FakeGitHub`, `GitHub` (Task 2); `load` (Task 3).
- Produces:

```python
# paths.py
class Paths:
    def __init__(self, root: Path)
    root; scaffold; session; templates; specs; dev          # directories
    manifest      # session/manifest.toml
    repo          # session/repo.json
    lock          # session/lock.json
    approvals     # session/approvals.json
    unavailable   # session/unavailable.json
    ruleset_out   # session/protect-main.json
    shipped       # templates/shipped.sha256
    workflow      # root/.github/workflows/first-session.yml
    @classmethod
    def discover(cls) -> "Paths"            # root is two levels above the firstsession package

# state.py
@dataclass
class RepoIdentity: owner: str; name: str; private: bool; default_branch: str
    html_url: str                           # property: https://github.com/{owner}/{name}
@dataclass
class IssueRef: number: int; id: int
@dataclass
class Lock: milestone: int | None = None; issues: dict[str, IssueRef] = field(default_factory=dict); pr: int | None = None
@dataclass
class Approval: text: str; by: str; at: str     # at is UTC ISO-8601
@dataclass
class Approvals: gates: dict[str, Approval] = field(default_factory=dict); confirmations: dict[str, Approval] = field(default_factory=dict)
def load_repo(p: Paths) -> RepoIdentity         # raises NotInitialised when repo.json is missing
def save_repo(p: Paths, r: RepoIdentity) -> None
def load_lock(p: Paths) -> Lock                 # empty Lock when the file is missing
def save_lock(p: Paths, lock: Lock) -> None
def load_approvals(p: Paths) -> Approvals; def save_approvals(p: Paths, a: Approvals) -> None
def load_unavailable(p: Paths) -> dict[str, str]; def save_unavailable(p: Paths, u: dict[str, str]) -> None

# deliverables.py
@dataclass(frozen=True)
class Deliverable: id: str; title: str; group: str       # group: "process" | "files" | "github"
DELIVERABLES: tuple[Deliverable, ...]
def by_id(id: str) -> Deliverable                        # KeyError when unknown

# cli.py
def main(argv: list[str] | None = None, *, paths: Paths | None = None, runner: Runner = run_gh) -> int

# dev/tests/helpers.py
FIXTURES: Path
def make_instance(tmp: Path) -> Paths     # copies the template's files except scaffold/dev and scaffold/session into tmp,
                                          # runs git init -b main and one commit, saves RepoIdentity("octo","demo",False,"main")
def client(fake: FakeGitHub) -> GitHub
def fixture_manifest() -> Manifest
```

Lock keys: a phase's epic is keyed by its version (`"v0.1.0"`), a sub-issue by its manifest key. All state files are JSON with two-space indent and a trailing newline.

The registry, in report order:

| ID | Title | Group |
| :--- | :--- | :--- |
| `P-GATE-1` | Direction approved by the owner (Gate 1) | process |
| `P-GATE-2` | Roadmap approved by the owner (Gate 2) | process |
| `F-README` | Product README | files |
| `F-LICENSE` | License | files |
| `F-PRODUCT` | Product specification | files |
| `F-ADR` | Stack decision (ADR-0001) | files |
| `F-ROADMAP` | Roadmap to v1.0.0 | files |
| `F-AGENTS` | Agent guide | files |
| `F-CLAUDE` | Claude Code entry point | files |
| `F-COPILOT` | Copilot entry point | files |
| `F-CONTRIBUTING` | Contributing guide | files |
| `F-SECURITY` | Security policy | files |
| `F-CODEOWNERS` | Code owners | files |
| `F-ISSUE-TEMPLATES` | Issue templates | files |
| `F-PR-TEMPLATE` | Pull request template | files |
| `F-PR-CONVENTIONS` | PR conventions check | files |
| `F-SECRET-SCAN` | Secret scan workflow | files |
| `F-CODEQL` | CodeQL workflow | files |
| `F-DEPENDABOT` | Dependabot configuration | files |
| `F-HYGIENE` | Repository hygiene files | files |
| `F-MARKERS` | No unwritten sections | files |
| `F-PATHS` | Nothing outside the allowed paths | files |
| `G-LABELS` | Labels | github |
| `G-MILESTONE` | Milestone v1.0.0 | github |
| `G-EPICS` | Phase epics | github |
| `G-SUB-ISSUES` | Sub-issues | github |
| `G-SCAFFOLD-ISSUE` | Scaffold sub-issue | github |
| `G-RULESET` | Protect main ruleset | github |
| `G-MERGE-SETTINGS` | Merge settings | github |
| `G-SECRET-SCANNING` | Secret scanning | github |
| `G-PUSH-PROTECTION` | Push protection | github |
| `G-DEPENDABOT-ALERTS` | Dependabot alerts | github |
| `G-DEPENDABOT-UPDATES` | Dependabot security updates | github |
| `G-VULN-REPORTING` | Private vulnerability reporting | github |
| `G-PR` | Docs pull request | github |

`scaffold/DELIVERABLES.md` carries the same 35 rows as a table with a third column, "How it is verified", one plain sentence each taken from §6 and §9.3, preceded by two sentences saying this list is the contract of the first session and that `scaffold/first-session check` reports against these IDs.

CLI in this task: `scaffold/first-session` exits 2 with `first-session needs Python 3.11 or later` on an older interpreter, puts its own directory on `sys.path` and calls `main`. `main` defines every subcommand (`init`, `plan`, `apply`, `render`, `check`, `record`, `finish`); only `record` is implemented here, the others print `not implemented` and return 2 until their tasks. Exit codes for the whole tool: 0 success; 1 a check fails, `finish` refuses, or `apply` hits an error; 2 a usage or precondition error.

`record` forms: `record gate {1|2} --text TEXT [--by NAME]`, `record confirm ID --text TEXT [--by NAME]`, `record pr NUMBER`. `--by` defaults to the repository owner. `record confirm` accepts only an ID whose group is `github`; any other ID is a usage error naming the valid group. Empty `--text` is a usage error. Each prints one line saying what was recorded.

- [ ] **Step 1: Write the failing tests**

```python
class State(unittest.TestCase):
    def test_round_trips(self):
        with tempfile.TemporaryDirectory() as d:
            p = Paths(Path(d)); p.session.mkdir(parents=True)
            save_repo(p, RepoIdentity("octo", "demo", False, "main"))
            self.assertEqual(load_repo(p).html_url, "https://github.com/octo/demo")
            save_lock(p, Lock(milestone=1, issues={"v0.1.0": IssueRef(1, 1001)}, pr=6))
            self.assertEqual(load_lock(p), Lock(1, {"v0.1.0": IssueRef(1, 1001)}, 6))
            self.assertEqual(load_lock(Paths(Path(d) / "none")), Lock())
            save_unavailable(p, {"F-CODEQL": "why"}); self.assertEqual(load_unavailable(p), {"F-CODEQL": "why"})

    def test_missing_repo_identity(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(NotInitialised):
            load_repo(Paths(Path(d)))

class Record(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.p = make_instance(Path(self.tmp.name))
    def tearDown(self): self.tmp.cleanup()

    def test_gate_is_recorded_verbatim(self):
        self.assertEqual(main(["record", "gate", "2", "--text", "Approved, go ahead."], paths=self.p), 0)
        a = load_approvals(self.p).gates["2"]
        self.assertEqual((a.text, a.by), ("Approved, go ahead.", "octo")); self.assertRegex(a.at, r"^\d{4}-\d\d-\d\dT")

    def test_confirm_only_for_github_items(self):
        self.assertEqual(main(["record", "confirm", "G-DEPENDABOT-ALERTS", "--text", "It is on."], paths=self.p), 0)
        self.assertIn("G-DEPENDABOT-ALERTS", load_approvals(self.p).confirmations)
        self.assertEqual(main(["record", "confirm", "F-README", "--text", "fine"], paths=self.p), 2)
        self.assertEqual(main(["record", "confirm", "G-NOPE", "--text", "fine"], paths=self.p), 2)

    def test_empty_text_is_refused(self):
        self.assertEqual(main(["record", "gate", "1", "--text", "  "], paths=self.p), 2)

    def test_pr_number(self):
        self.assertEqual(main(["record", "pr", "6"], paths=self.p), 0); self.assertEqual(load_lock(self.p).pr, 6)

    def test_uninitialised(self):
        self.p.repo.unlink(); self.assertEqual(main(["record", "pr", "6"], paths=self.p), 2)

class Registry(unittest.TestCase):
    def test_ids_are_unique_and_grouped(self):
        ids = [d.id for d in DELIVERABLES]
        self.assertEqual(len(ids), 35); self.assertEqual(len(set(ids)), 35)
        for d in DELIVERABLES:
            self.assertEqual(d.group, {"P": "process", "F": "files", "G": "github"}[d.id[0]])

    def test_deliverables_md_lists_exactly_the_registry(self):
        text = (Path(__file__).resolve().parents[2] / "DELIVERABLES.md").read_text()
        self.assertEqual(re.findall(r"(?m)^\| `([PFG]-[A-Z0-9-]+)` \|", text), [d.id for d in DELIVERABLES])
```

- [ ] **Step 2: Run to verify failure** — Expected: ImportError.
- [ ] **Step 3: Implement** `paths.py`, `state.py`, `deliverables.py`, `helpers.py`, `cli.py` with `record`, and the `scaffold/first-session` entry point (executable).
- [ ] **Step 4: Write `scaffold/DELIVERABLES.md`.**
- [ ] **Step 5: Run** — Expected: 9 tests, OK. Also run `scaffold/first-session record pr x` and expect exit 2 with a usage message.
- [ ] **Step 6: Commit and push** — `git commit -m "feat(tool): add session state, deliverable registry and the record command"`

---

### Task 5: Desired GitHub state

**Files:**
- Create: `scaffold/firstsession/desired.py`, `scaffold/templates/protect-main.json`
- Test: `scaffold/dev/tests/test_desired.py`

**Interfaces:**
- Consumes: `Manifest`, `Phase`, `Issue` (Task 3).
- Produces:

```python
EPIC_LABEL = "epic"; EPIC_DESCRIPTION = "Parent tracking issue for a release phase"
EPIC_COLOR = "5319e7"; AREA_COLOR = "1d76db"
MILESTONE_TITLE = "v1.0.0"; RULESET_NAME = "Protect main"
REQUIRED_CHECKS = ("PR Conventions", "Secret scan")
MERGE_SETTINGS = {"allow_squash_merge": True, "allow_merge_commit": False, "delete_branch_on_merge": True,
                  "squash_merge_commit_title": "PR_TITLE", "squash_merge_commit_message": "COMMIT_MESSAGES"}
@dataclass(frozen=True)
class Label: name: str; description: str; color: str
def labels(m: Manifest) -> list[Label]                 # epic first, then area:<name> in manifest order
def epic_title(p: Phase) -> str
def epic_labels(p: Phase) -> list[str]
def epic_body(p: Phase, adr_path: str) -> str
def issue_labels(i: Issue) -> list[str]
def issue_body(i: Issue) -> str
def ruleset(required_approvals: int, template: dict) -> dict     # a deep copy with the approval count set
```

`scaffold/templates/protect-main.json`:

```json
{
  "name": "Protect main",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "required_linear_history"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 0,
      "dismiss_stale_reviews_on_push": false,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": true}},
    {"type": "required_status_checks", "parameters": {
      "strict_required_status_checks_policy": true,
      "required_status_checks": [{"context": "PR Conventions"}, {"context": "Secret scan"}]}}
  ]
}
```

These field names come from the author's knowledge of the rulesets API and could not be checked against the documentation from this environment. They are confirmed against the live API in Task 17. If GitHub rejects the payload there, fix it here.

- [ ] **Step 1: Write the failing tests**

```python
class Desired(unittest.TestCase):
    def setUp(self): self.m = fixture_manifest()

    def test_labels(self):
        self.assertEqual(labels(self.m), [
            Label("epic", "Parent tracking issue for a release phase", "5319e7"),
            Label("area:devops", "CI, tooling and releases", "1d76db"),
            Label("area:booking", "Catalogue, reservations and returns", "1d76db")])

    def test_epic(self):
        p = self.m.phases[0]
        self.assertEqual(epic_title(p), "[v0.1.0] Foundation")
        self.assertEqual(epic_labels(p), ["epic", "area:devops", "area:booking"])
        self.assertEqual(epic_body(p, "docs/adr/0001-stack.md"),
            "## Goal\nA member can reserve one tool.\n\n"
            "## Exit Criteria\n- [ ] A reservation survives a restart.\n\n"
            "See `docs/ROADMAP.md` and `docs/adr/0001-stack.md` for full details.\n")

    def test_issue(self):
        i = self.m.phases[0].issues[1]
        self.assertEqual(issue_labels(i), ["area:booking"])
        self.assertEqual(issue_body(i),
            "## Scope\nA member reserves an available tool for a date range.\n\n"
            "## Acceptance Criteria\n- [ ] A reservation for an available tool succeeds.\n"
            "- [ ] An overlapping reservation is rejected.\n")

    def test_scaffold_issue_lists_the_ten_gates_in_order(self):
        body = issue_body(self.m.phases[0].issues[0])
        boxes = re.findall(r"(?m)^- \[ \] (.*)$", body)
        self.assertEqual(len(boxes), 10)
        self.assertEqual(boxes[0], "The service builds and starts from a documented entry point.")
        self.assertEqual(boxes[9], "An example environment file exists and no secret is committed.")

    def test_ruleset(self):
        template = json.loads((Path(__file__).resolve().parents[2] / "templates/protect-main.json").read_text())
        r = ruleset(2, template)
        pr = next(x for x in r["rules"] if x["type"] == "pull_request")["parameters"]
        self.assertEqual(pr["required_approving_review_count"], 2)
        self.assertEqual(template["rules"][3]["parameters"]["required_approving_review_count"], 0)   # not mutated
        checks = next(x for x in r["rules"] if x["type"] == "required_status_checks")["parameters"]
        self.assertEqual([c["context"] for c in checks["required_status_checks"]], list(REQUIRED_CHECKS))
```

A scaffold issue that also has `acceptance` lists the gates first, then the acceptance items.

- [ ] **Step 2: Run to verify failure.** **Step 3: Implement.** **Step 4: Run** — Expected: 5 tests, OK.
- [ ] **Step 5: Commit and push** — `git commit -m "feat(tool): define the desired GitHub state"`

---

### Task 6: Plan and apply, issues side

**Files:**
- Create: `scaffold/firstsession/apply.py`
- Test: `scaffold/dev/tests/test_apply_issues.py`

**Interfaces:**
- Consumes: Tasks 2–5.
- Produces:

```python
@dataclass(frozen=True)
class Action: kind: str; target: str        # kind: "create" | "update" | "link" | "set"
@dataclass(frozen=True)
class Refusal: item: str; what: str; command: str; ui: str      # item is a deliverable ID
@dataclass
class Outcome:
    actions: list[Action]; refusals: list[Refusal]; unavailable: dict[str, str]; orphans: list[str]
class ApplyError(Exception): ...            # an unexpected status; message names the step and the response
def reconcile_issues(gh: GitHub, m: Manifest, lock: Lock, adr_path: str, *,
                     dry_run: bool, save: Callable[[Lock], None]) -> Outcome
```

Behavior:

- Order: labels, milestone, then for each phase its epic followed by its sub-issues, then the sub-issue links. On an empty repository this numbers the fixture's issues 1–5.
- Labels: create missing ones; update a label whose description or color differs.
- Milestone: found by title `v1.0.0` in `milestones?state=all`; created or its description updated.
- Issues: an entry in the lock is fetched by number. Without one, the tool lists `issues?milestone=<n>&state=all`, ignores entries that have a `pull_request` key, and adopts an issue whose title equals the wanted title exactly. Otherwise it creates the issue. `save(lock)` is called after every creation or adoption.
- An existing issue is updated when its title, body, milestone or label set differs from the desired one. Labels the manifest does not know about are left alone.
- Links: for each epic, `issues/<epic>/sub_issues` is read and missing links are added with `{"sub_issue_id": <id>}`.
- Lock entries whose key is no longer in the manifest go to `orphans` as `#<number> <title>`. Nothing is closed.
- A refused write (401 or 403) on labels, milestone or issues stops the issue work and adds one `Refusal(item, what, "scaffold/first-session apply", "Run this command yourself with a credential that can create issues, labels and milestones.")` where `item` is `G-LABELS`, `G-MILESTONE` or `G-EPICS`.
- Any other non-2xx status raises `ApplyError`. `GhError` propagates unchanged.
- With `dry_run=True` no request other than `GET` is made, `save` is never called, and actions describe what would happen.

Action targets are written as: `label "area:booking"`, `milestone "v1.0.0"`, `issue "[v0.1.0] Foundation"`, `"Reserve a tool" under "[v0.1.0] Foundation"` (kind `link`).

- [ ] **Step 1: Write the failing tests**

```python
def run(fake, m=None, lock=None, dry_run=False):
    lock = lock if lock is not None else Lock()
    out = reconcile_issues(client(fake), m or fixture_manifest(), lock, "docs/adr/0001-stack.md",
                           dry_run=dry_run, save=lambda l: None)
    return out, lock

def writes(fake): return [(m, p) for m, p, b in fake.calls if m != "GET"]

class ApplyIssues(unittest.TestCase):
    def test_plan_lists_everything_and_writes_nothing(self):
        fake = FakeGitHub(); out, _ = run(fake, dry_run=True)
        self.assertEqual([(a.kind, a.target) for a in out.actions], [
            ("create", 'label "epic"'), ("create", 'label "area:devops"'), ("create", 'label "area:booking"'),
            ("create", 'milestone "v1.0.0"'),
            ("create", 'issue "[v0.1.0] Foundation"'), ("create", 'issue "Scaffold the repository, dev environment and CI"'),
            ("create", 'issue "Reserve a tool"'), ("create", 'issue "[v1.0.0] Release"'), ("create", 'issue "Publish v1.0.0"'),
            ("link", '"Scaffold the repository, dev environment and CI" under "[v0.1.0] Foundation"'),
            ("link", '"Reserve a tool" under "[v0.1.0] Foundation"'), ("link", '"Publish v1.0.0" under "[v1.0.0] Release"')])
        self.assertEqual(writes(fake), [])

    def test_apply_creates_in_roadmap_order(self):
        fake = FakeGitHub(); out, lock = run(fake)
        self.assertEqual({k: v.number for k, v in lock.issues.items()},
                         {"v0.1.0": 1, "scaffold": 2, "reserve": 3, "v1.0.0": 4, "release": 5})
        self.assertEqual(lock.milestone, 1)
        self.assertEqual([i["number"] for i in fake.handle("GET", "issues/1/sub_issues", None)[1]], [2, 3])
        self.assertEqual(fake.issues[3]["milestone"]["number"], 1)
        self.assertEqual([l["name"] for l in fake.issues[1]["labels"]], ["epic", "area:devops", "area:booking"])

    def test_second_apply_changes_nothing(self):
        fake = FakeGitHub(); _, lock = run(fake); fake.calls.clear()
        out, _ = run(fake, lock=lock)
        self.assertEqual((out.actions, writes(fake)), ([], []))

    def test_hand_edited_issue_is_restored(self):
        fake = FakeGitHub(); _, lock = run(fake); fake.issues[3]["title"] = "changed by hand"; fake.calls.clear()
        out, _ = run(fake, lock=lock)
        self.assertEqual([(a.kind, a.target) for a in out.actions], [("update", 'issue "Reserve a tool"')])
        self.assertEqual(writes(fake), [("PATCH", "issues/3")])

    def test_lost_lock_adopts_by_title(self):
        fake = FakeGitHub(); run(fake); fake.calls.clear()
        _, lock = run(fake, lock=Lock())
        self.assertEqual(lock.issues["release"].number, 5)
        self.assertNotIn(("POST", "issues"), writes(fake))

    def test_pull_request_with_the_same_title_is_not_adopted(self):
        fake = FakeGitHub(); fake.handle("POST", "milestones", {"title": "v1.0.0", "description": "x"})
        fake.add_pull(1, "Reserve a tool", "docs/x", milestone=1)
        _, lock = run(fake)
        self.assertNotEqual(lock.issues["reserve"].number, 1)

    def test_failure_midway_keeps_progress_and_resumes(self):
        fake = FakeGitHub(); fake.fail_after[("POST", "issues")] = 2; saved = []
        lock = Lock()
        with self.assertRaises(GhError):
            reconcile_issues(client(fake), fixture_manifest(), lock, "docs/adr/0001-stack.md",
                             dry_run=False, save=lambda l: saved.append(len(l.issues)))
        self.assertEqual(saved[-1], 2)
        fake.fail_after.clear(); run(fake, lock=lock)
        titles = [i["title"] for i in fake.issues.values()]
        self.assertEqual((len(titles), len(set(titles))), (5, 5))

    def test_removed_entry_is_reported_not_closed(self):
        fake = FakeGitHub(); _, lock = run(fake); fake.calls.clear()
        trimmed = dataclasses.replace(fixture_manifest(), phases=(
            dataclasses.replace(fixture_manifest().phases[0], issues=fixture_manifest().phases[0].issues[:1]),
            fixture_manifest().phases[1]))
        out, _ = run(fake, m=trimmed, lock=lock)
        self.assertEqual(out.orphans, ["#3 Reserve a tool"])
        self.assertEqual(fake.issues[3]["state"], "open"); self.assertEqual(writes(fake), [])

    def test_refused_issue_creation_stops_and_reports(self):
        fake = FakeGitHub(); fake.refuse.add(("POST", "issues")); out, _ = run(fake)
        self.assertEqual([(r.item, r.command) for r in out.refusals], [("G-EPICS", "scaffold/first-session apply")])
        self.assertEqual(writes(fake).count(("POST", "issues")), 1)

    def test_unexpected_status_raises(self):
        fake = FakeGitHub(); fake.handle = lambda m, p, b: (500, {"message": "boom"})
        with self.assertRaisesRegex(ApplyError, "boom"): run(fake)

    def test_special_characters_survive(self):
        m = fixture_manifest(); title = 'Reserve a `tool` "now" | é'
        issue = dataclasses.replace(m.phases[0].issues[1], title=title)
        m = dataclasses.replace(m, phases=(dataclasses.replace(m.phases[0], issues=(m.phases[0].issues[0], issue)), m.phases[1]))
        fake = FakeGitHub(); run(fake, m=m)
        self.assertEqual(fake.issues[3]["title"], title)
```

- [ ] **Step 2: Run to verify failure.** **Step 3: Implement `reconcile_issues`.** **Step 4: Run** — Expected: 11 tests, OK.
- [ ] **Step 5: Commit and push** — `git commit -m "feat(tool): plan and apply labels, milestone, issues and sub-issue links"`

---

### Task 7: Plan and apply, settings side, and the `plan` and `apply` commands

**Files:**
- Modify: `scaffold/firstsession/apply.py`, `scaffold/firstsession/cli.py`
- Test: `scaffold/dev/tests/test_apply_settings.py`, `scaffold/dev/tests/test_cli_apply.py`

**Interfaces:**
- Consumes: Task 6's `Outcome`, `Refusal`, `Action`; `desired.ruleset`, `MERGE_SETTINGS`; `Paths.ruleset_out`.
- Produces:

```python
def reconcile_settings(gh: GitHub, m: Manifest, repo: RepoIdentity, paths: Paths, *, dry_run: bool) -> Outcome
def reconcile(gh: GitHub, m: Manifest, repo: RepoIdentity, paths: Paths, *, dry_run: bool) -> Outcome
def find_adr(paths: Paths) -> str | None        # "docs/adr/0001-<slug>.md" when exactly one file matches
```

`reconcile` runs the issues side, then the settings side, and merges the outcomes. It loads and saves the lock through `state`, and saves `outcome.unavailable` merged into `unavailable.json` when not a dry run.

Settings steps, each read first and written only when different:

| Step | Read | Write | Item |
| :--- | :--- | :--- | :--- |
| Ruleset | `GET rulesets`, then `GET rulesets/<id>` for the one named `Protect main` | `POST rulesets`, or `PUT rulesets/<id>` when the stored name, enforcement, conditions or rules differ | `G-RULESET` |
| Merge settings | `GET ""` | `PATCH ""` with `MERGE_SETTINGS` | `G-MERGE-SETTINGS` |
| Secret scanning and push protection | `GET ""` → `security_and_analysis` | `PATCH ""` with `{"security_and_analysis": {"secret_scanning": {"status": "enabled"}, "secret_scanning_push_protection": {"status": "enabled"}}}` | `G-SECRET-SCANNING`, `G-PUSH-PROTECTION` |
| Dependabot alerts | `GET vulnerability-alerts` (204 on) | `PUT vulnerability-alerts` | `G-DEPENDABOT-ALERTS` |
| Dependabot security updates | `GET ""` → `security_and_analysis.dependabot_security_updates` | `PUT automated-security-fixes` | `G-DEPENDABOT-UPDATES` |
| Private vulnerability reporting | `GET private-vulnerability-reporting` | `PUT private-vulnerability-reporting` | `G-VULN-REPORTING` |
| Code scanning availability | private repositories only: `GET code-scanning/alerts?per_page=1` | none | `F-CODEQL` |

Rules:

- The resolved ruleset is always written to `paths.ruleset_out`, including on a dry run, so the owner can import it.
- A refused read is treated as "state unknown": the write is attempted. A refused write (401, 403, or 404 on these fixed paths) adds a `Refusal` and the next step runs.
- A 422 on the secret-scanning `PATCH` records both `G-SECRET-SCANNING` and `G-PUSH-PROTECTION` as unavailable with GitHub's message.
- On a private repository, `G-VULN-REPORTING` is recorded as unavailable with `Private vulnerability reporting is only offered on public repositories.` and not attempted.
- A 403 from `code-scanning/alerts` whose message contains `must be enabled` (case-insensitive) records `F-CODEQL` as unavailable with that message.

Refusal text, with `{o}/{r}` filled in:

| Item | `command` | `ui` |
| :--- | :--- | :--- |
| `G-RULESET` | `gh api -X POST repos/{o}/{r}/rulesets --input scaffold/session/protect-main.json` | `Settings → Rules → Rulesets → New ruleset → Import a ruleset, and choose scaffold/session/protect-main.json` |
| `G-MERGE-SETTINGS` | `gh api -X PATCH repos/{o}/{r} -F allow_squash_merge=true -F allow_merge_commit=false -F delete_branch_on_merge=true -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=COMMIT_MESSAGES` | `Settings → General → Pull Requests: allow squash merging with the pull request title as the default commit message, turn off merge commits, and turn on automatic deletion of head branches` |
| `G-SECRET-SCANNING` | `gh api -X PATCH repos/{o}/{r} --input - <<< '{"security_and_analysis":{"secret_scanning":{"status":"enabled"},"secret_scanning_push_protection":{"status":"enabled"}}}'` | `Settings → Advanced Security: enable secret scanning and push protection` |
| `G-DEPENDABOT-ALERTS` | `gh api -X PUT repos/{o}/{r}/vulnerability-alerts` | `Settings → Advanced Security: enable Dependabot alerts` |
| `G-DEPENDABOT-UPDATES` | `gh api -X PUT repos/{o}/{r}/automated-security-fixes` | `Settings → Advanced Security: enable Dependabot security updates` |
| `G-VULN-REPORTING` | `gh api -X PUT repos/{o}/{r}/private-vulnerability-reporting` | `Settings → Advanced Security: enable private vulnerability reporting` |

CLI:

- `plan`: needs `repo.json` and a valid manifest, else exit 2 printing every manifest problem. Prints one line per action as `<kind>  <target>`, then `Nothing is written by plan.` Exit 0.
- `apply`: additionally needs a recorded Gate 2 approval and an ADR found by `find_adr`; without either, exit 2 with a message naming what is missing, and no request is made. Prints the actions, then a `Needs the owner` section with each refusal's `what`, `command` and `ui`, a `Not available on this repository` section, and an `In the lock but not in the manifest` section for orphans. Exit 0 unless `ApplyError` or `GhError` was raised, then print it and exit 1.

- [ ] **Step 1: Write the failing tests**

```python
class ApplySettings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.p = make_instance(Path(self.tmp.name))
        self.repo = RepoIdentity("octo", "demo", False, "main"); self.m = fixture_manifest()
    def tearDown(self): self.tmp.cleanup()
    def go(self, fake, dry_run=False):
        return reconcile_settings(client(fake), self.m, self.repo, self.p, dry_run=dry_run)

    def test_everything_is_set_on_a_public_repo(self):
        fake = FakeGitHub(); out = self.go(fake)
        self.assertEqual(out.refusals, [])
        self.assertEqual(fake.rulesets[1]["name"], "Protect main")
        self.assertEqual(json.loads(self.p.ruleset_out.read_text())["name"], "Protect main")
        s = fake.handle("GET", "", None)[1]
        self.assertEqual({k: s[k] for k in MERGE_SETTINGS}, MERGE_SETTINGS)
        self.assertEqual(s["security_and_analysis"]["secret_scanning_push_protection"]["status"], "enabled")
        self.assertEqual(s["security_and_analysis"]["dependabot_security_updates"]["status"], "enabled")
        self.assertEqual(fake.handle("GET", "vulnerability-alerts", None)[0], 204)
        self.assertTrue(fake.handle("GET", "private-vulnerability-reporting", None)[1]["enabled"])

    def test_second_run_writes_nothing(self):
        fake = FakeGitHub(); self.go(fake); fake.calls.clear(); out = self.go(fake)
        self.assertEqual(([c for c in fake.calls if c[0] != "GET"], out.actions), ([], []))

    def test_changed_ruleset_is_put_back(self):
        fake = FakeGitHub(); self.go(fake); fake.rulesets[1]["enforcement"] = "disabled"; fake.calls.clear(); self.go(fake)
        self.assertIn(("PUT", "rulesets/1"), [(m, p) for m, p, b in fake.calls])

    def test_refused_steps_continue_with_owner_instructions(self):
        fake = FakeGitHub(); fake.refuse |= {("POST", "rulesets"), ("PUT", "vulnerability-alerts")}
        out = self.go(fake)
        self.assertEqual([r.item for r in out.refusals], ["G-RULESET", "G-DEPENDABOT-ALERTS"])
        self.assertEqual(out.refusals[0].command,
                         "gh api -X POST repos/octo/demo/rulesets --input scaffold/session/protect-main.json")
        self.assertTrue(fake.handle("GET", "private-vulnerability-reporting", None)[1]["enabled"])

    def test_private_repo_without_paid_features(self):
        fake = FakeGitHub(private=True); self.repo = RepoIdentity("octo", "demo", True, "main"); out = self.go(fake)
        self.assertEqual(sorted(out.unavailable), ["F-CODEQL", "G-PUSH-PROTECTION", "G-SECRET-SCANNING", "G-VULN-REPORTING"])
        self.assertEqual(out.unavailable["G-SECRET-SCANNING"], "Secret scanning is not available for this repository.")

    def test_dry_run_writes_only_the_ruleset_file(self):
        fake = FakeGitHub(); out = self.go(fake, dry_run=True)
        self.assertEqual([c for c in fake.calls if c[0] != "GET"], [])
        self.assertTrue(self.p.ruleset_out.exists())
        self.assertIn(("create", 'ruleset "Protect main"'), [(a.kind, a.target) for a in out.actions])

class CliApply(unittest.TestCase):
    # setUp: make_instance, copy fixtures/manifest.toml to p.manifest, write docs/adr/0001-stack.md
    def test_plan_prints_and_writes_nothing(self):
        fake = FakeGitHub()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["plan"], paths=self.p, runner=fake.runner), 0)
        self.assertIn('create  issue "[v0.1.0] Foundation"', out.getvalue())
        self.assertIn("Nothing is written by plan.", out.getvalue())
        self.assertEqual([c for c in fake.calls if c[0] != "GET"], [])

    def test_apply_needs_gate_2(self):
        fake = FakeGitHub()
        self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 2); self.assertEqual(fake.calls, [])

    def test_apply_needs_the_adr(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        (self.p.root / "docs/adr/0001-stack.md").unlink()
        self.assertEqual(main(["apply"], paths=self.p, runner=FakeGitHub().runner), 2)

    def test_apply_saves_lock_and_unavailable(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        self.assertEqual(main(["apply"], paths=self.p, runner=FakeGitHub().runner), 0)
        self.assertEqual(load_lock(self.p).issues["release"].number, 5)

    def test_invalid_manifest_lists_problems(self):
        self.p.manifest.write_text("[project]\n")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["plan"], paths=self.p, runner=FakeGitHub().runner), 2)
        self.assertIn("milestone.description", err.getvalue())

    def test_gh_failure_exits_1(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        fake = FakeGitHub(); fake.fail_after[("POST", "issues")] = 1
        self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 1)
        self.assertEqual(len(load_lock(self.p).issues), 1)
```

- [ ] **Step 2: Run to verify failure.** **Step 3: Implement.** **Step 4: Run** — Expected: 12 tests, OK; then `scaffold/dev/run-tests` for the whole suite.
- [ ] **Step 5: Commit and push** — `git commit -m "feat(tool): apply ruleset, merge and security settings with an owner path for refused steps"`

---

### Task 8: Render and the templates

**Files:**
- Create: `scaffold/firstsession/render.py`, `scaffold/templates/CONTRIBUTING.md`, `scaffold/templates/SECURITY.md`, `scaffold/templates/PULL_REQUEST_TEMPLATE.md`, `scaffold/templates/CODEOWNERS`, `scaffold/templates/ISSUE_TEMPLATE/config.yml`, `scaffold/templates/ISSUE_TEMPLATE/bug_report.yml`, `scaffold/dev/tests/fixtures/roadmap.golden.md`
- Modify: `scaffold/firstsession/cli.py`, `scaffold/dev/tests/helpers.py` (add the `REPO` and `LOCK` constants shown in Step 1, for later tasks to reuse)
- Test: `scaffold/dev/tests/test_render.py`, `scaffold/dev/tests/test_templates.py`

**Interfaces:**
- Consumes: `Manifest`, `RepoIdentity`, `Lock`, `Paths`.
- Produces:

```python
DERIVED = {                                   # always overwritten
    "docs/ROADMAP.md": None,                  # produced by roadmap()
    ".github/CODEOWNERS": "CODEOWNERS",
    ".github/ISSUE_TEMPLATE/config.yml": "ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml": "ISSUE_TEMPLATE/bug_report.yml"}
INSTALL_ONCE = {                              # written only when the destination does not exist
    "CONTRIBUTING.md": "CONTRIBUTING.md", "SECURITY.md": "SECURITY.md",
    ".github/PULL_REQUEST_TEMPLATE.md": "PULL_REQUEST_TEMPLATE.md"}
class TemplateError(Exception): ...
def roadmap(m: Manifest, repo: RepoIdentity, lock: Lock) -> str
def fill(template_text: str, m: Manifest, repo: RepoIdentity) -> str     # raises TemplateError on an unknown {{token}}
def render_all(m: Manifest, repo: RepoIdentity, lock: Lock, paths: Paths) -> list[str]   # destinations written, in order
```

Tokens: `{{owner}}`, `{{repo}}`, `{{name}}` (project name), `{{areas}}` (one line per area, eight spaces of indent, `- ` and the JSON-quoted string `<name>: <description>`).

`roadmap()` output for the fixture with lock `{milestone: 1, v0.1.0: 1, scaffold: 2, reserve: 3, v1.0.0: 4, release: 5}` is the golden file:

````markdown
# `Lendwell` — Roadmap to `v1.0.0`

All work toward General Availability is tracked under the single [**`v1.0.0` GitHub Milestone**](https://github.com/octo/demo/milestone/1), organized into **2 vertical phases** (`v0.1.0` → `v1.0.0`) using GitHub Parent Issues (`epic`) and native Sub-Issues.

Each phase ships runnable, tested, documented software rather than disconnected horizontal layers.

```mermaid
flowchart LR
    M1["v0.1.0 (#1)\nFoundation"] --> M2["v1.0.0 (#4)\nRelease"]
```

---

## Phase 1 — `v0.1.0`: Foundation ([#1](https://github.com/octo/demo/issues/1))

**Goal:** A member can reserve one tool.

### Sub-Issues
- [#2](https://github.com/octo/demo/issues/2) — Scaffold the repository, dev environment and CI
- [#3](https://github.com/octo/demo/issues/3) — Reserve a tool

### Exit Criteria
- A reservation survives a restart.

---

## Phase 2 — `v1.0.0`: Release ([#4](https://github.com/octo/demo/issues/4))

**Goal:** Lendwell is ready for a library to rely on.

### Sub-Issues
- [#5](https://github.com/octo/demo/issues/5) — Publish v1.0.0

### Exit Criteria
- A fresh install follows the published guide without help.

### `v1.0.0` GA Release Checklist
- [ ] No open P0 bugs.

---

## Post-`v1.0.0` Horizons (Future)
- Multi-branch libraries.
````

With three or more phases the chart's later lines read `    M2 --> M3["v0.3.0 (#11)\nName"]`. Where the lock has no number for something, the reference is omitted: the milestone phrase loses its link, chart nodes read `"v0.1.0\nFoundation"`, phase headings end at the name, and sub-issue bullets are `- <title>`.

Template content:

- **`CODEOWNERS`:** a comment line, then `* @{{owner}}`.
- **`ISSUE_TEMPLATE/config.yml`:** `blank_issues_enabled: true` and one contact link named `Security Vulnerability Report` to `https://github.com/{{owner}}/{{repo}}/security/advisories/new`.
- **`ISSUE_TEMPLATE/bug_report.yml`:** name `Bug Report`; description `Report a bug in {{name}}`; labels `["bug"]`; fields `description` (required), `area` dropdown with `{{areas}}` (required), `reproduction` (required), `expected` labelled `Expected vs. Actual Behavior` (required), `environment` described as `Version or commit, and anything about your environment that may matter.`
- **`PULL_REQUEST_TEMPLATE.md`:** the sections `Summary`, `Linked Issue` (with `Closes #`), `Type of Change` (the seven checkboxes from `baas.to`'s template), `Testing & Verification` (two generic checkboxes: automated tests added or updated; verified locally), then `## Project Invariants (check all that apply)` followed by `<!-- scaffold:write documents.md#pr-template-invariants -->`.
- **`SECURITY.md`:** `# Security Policy`; `<!-- scaffold:write documents.md#security-intro -->`; `## Supported Versions` and `## Reporting a Vulnerability` adapted from `baas.to`'s `SECURITY.md` at `a86c41f0` with the product name replaced by `{{name}}`, keeping the private reporting route, the three items to include and the 48-hour acknowledgment; then `## Core Security Invariants in Scope` followed by `<!-- scaffold:write documents.md#security-invariants -->`.
- **`CONTRIBUTING.md`:** adapted from `baas.to`'s `CONTRIBUTING.md` at `a86c41f0`, product name replaced by `{{name}}`, with these six sections and markers:
  1. `Branch Protection (main)`: the six bullets, with the required-checks bullet reading "`PR Conventions` and `Secret scan` from the first session; the scaffold sub-issue adds the project's CI checks. CodeQL runs on every pull request and reports to the Security tab; it is not a required check until the scaffold sub-issue decides."
  2. `Branch Naming Convention`: the two formats, the prefix table without its Example column, the bot exemption note, then `<!-- scaffold:write documents.md#contributing-branch-examples -->`.
  3. `Commit Messages & PR Titles`: the format, the allowed types, the `!` rule, the enforcement note, then `<!-- scaffold:write documents.md#contributing-title-examples -->`.
  4. `Issue & Milestone Workflow`: the three bullets from `baas.to`, plus these sentences verbatim: "Each sub-issue is sized for one or two focused pull requests. Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues. Each pull request closes exactly one sub-issue."
  5. `Pull Request Checklist`: items for the conventions check, the issue link and tests, then `<!-- scaffold:write documents.md#contributing-invariants -->`.
  6. `Versioning & Releases`: Semantic Versioning, the `v0.N.0` phases and the release candidate, then `<!-- scaffold:write documents.md#contributing-compatibility -->`.

CLI `render`: needs `repo.json` and a valid manifest (exit 2 otherwise); calls `render_all` with the current lock; prints each written path, and for each `INSTALL_ONCE` file that already existed, `kept  <path>`.

- [ ] **Step 1: Write the failing tests**

```python
LOCK = Lock(1, {"v0.1.0": IssueRef(1, 1001), "scaffold": IssueRef(2, 1002), "reserve": IssueRef(3, 1003),
                "v1.0.0": IssueRef(4, 1004), "release": IssueRef(5, 1005)})
REPO = RepoIdentity("octo", "demo", False, "main")

class Render(unittest.TestCase):
    def test_roadmap_matches_the_golden_file(self):
        self.assertEqual(roadmap(fixture_manifest(), REPO, LOCK), (FIXTURES / "roadmap.golden.md").read_text())

    def test_preview_has_no_issue_references(self):
        text = roadmap(fixture_manifest(), REPO, Lock())
        self.assertNotRegex(text, r"#\d")
        self.assertNotIn("https://github.com/octo/demo", text)
        self.assertIn('M1["v0.1.0\\nFoundation"]', text); self.assertIn("- Reserve a tool\n", text)

    def test_three_phases_chain(self):
        m = fixture_manifest()
        mid = dataclasses.replace(m.phases[1], version="v0.2.0", name="Returns",
                                  issues=(dataclasses.replace(m.phases[1].issues[0], key="returns", title="Return a tool"),))
        text = roadmap(dataclasses.replace(m, phases=(m.phases[0], mid, m.phases[1])), REPO, Lock())
        self.assertIn('    M2 --> M3["v1.0.0\\nRelease"]', text); self.assertIn("**3 vertical phases**", text)

    def test_special_characters_are_kept(self):
        m = fixture_manifest(); title = 'Reserve a `tool` "now" | é'
        issue = dataclasses.replace(m.phases[0].issues[1], title=title)
        m = dataclasses.replace(m, phases=(dataclasses.replace(m.phases[0], issues=(m.phases[0].issues[0], issue)), m.phases[1]))
        self.assertIn(f"— {title}\n", roadmap(m, REPO, LOCK))

    def test_render_all(self):
        with tempfile.TemporaryDirectory() as d:
            p = make_instance(Path(d)); written = render_all(fixture_manifest(), REPO, LOCK, p)
            self.assertEqual(sorted(written), sorted([*DERIVED, *INSTALL_ONCE]))
            self.assertEqual((p.root / ".github/CODEOWNERS").read_text().splitlines()[-1], "* @octo")
            self.assertIn('        - "booking: Catalogue, reservations and returns"',
                          (p.root / ".github/ISSUE_TEMPLATE/bug_report.yml").read_text())
            self.assertIn("https://github.com/octo/demo/security/advisories/new",
                          (p.root / ".github/ISSUE_TEMPLATE/config.yml").read_text())
            self.assertIn("Lendwell", (p.root / "CONTRIBUTING.md").read_text())
            self.assertNotIn("{{", (p.root / "SECURITY.md").read_text())

    def test_install_once_keeps_the_agents_work(self):
        with tempfile.TemporaryDirectory() as d:
            p = make_instance(Path(d)); render_all(fixture_manifest(), REPO, LOCK, p)
            (p.root / "CONTRIBUTING.md").write_text("edited"); (p.root / ".github/CODEOWNERS").write_text("edited")
            written = render_all(fixture_manifest(), REPO, LOCK, p)
            self.assertEqual((p.root / "CONTRIBUTING.md").read_text(), "edited")
            self.assertNotIn("CONTRIBUTING.md", written)
            self.assertNotEqual((p.root / ".github/CODEOWNERS").read_text(), "edited")

    def test_unknown_token_is_an_error(self):
        with self.assertRaisesRegex(TemplateError, "nope"): fill("x {{nope}} y", fixture_manifest(), REPO)

class Templates(unittest.TestCase):
    T = Path(__file__).resolve().parents[2] / "templates"
    def test_contributing_lists_the_enforced_types_and_prefixes(self):
        wf = (Path(__file__).resolve().parents[3] / ".github/workflows/pr-conventions.yml").read_text()
        title_types, branch_types = [m.split("|") for m in re.findall(r'r"\^?\(?\(?((?:[a-z]+\|)+[a-z]+)\)', wf)[:2]]
        text = (self.T / "CONTRIBUTING.md").read_text()
        for t in title_types: self.assertIn(f"`{t}`", text)
        for t in branch_types: self.assertIn(f"`{t}/`", text)

    def test_contributing_states_atomicity_and_branch_ownership(self):
        text = (self.T / "CONTRIBUTING.md").read_text()
        for s in ["Each sub-issue is sized for one or two focused pull requests.",
                  "No branch carries work for two issues.", "Each pull request closes exactly one sub-issue."]:
            self.assertIn(s, text)

    def test_markers(self):
        found = {f.name: re.findall(r"<!-- scaffold:write (\S+) -->", f.read_text())
                 for f in [self.T / "CONTRIBUTING.md", self.T / "SECURITY.md", self.T / "PULL_REQUEST_TEMPLATE.md"]}
        self.assertEqual(found, {
            "CONTRIBUTING.md": ["documents.md#contributing-branch-examples", "documents.md#contributing-title-examples",
                                "documents.md#contributing-invariants", "documents.md#contributing-compatibility"],
            "SECURITY.md": ["documents.md#security-intro", "documents.md#security-invariants"],
            "PULL_REQUEST_TEMPLATE.md": ["documents.md#pr-template-invariants"]})

    def test_security_keeps_private_reporting_and_48_hours(self):
        text = (self.T / "SECURITY.md").read_text()
        self.assertIn("48 hours", text); self.assertIn("Private Vulnerability Reporting", text)

    def test_ruleset_template_checks_match_the_jobs(self):
        r = json.loads((self.T / "protect-main.json").read_text())
        ctx = [c["context"] for x in r["rules"] if x["type"] == "required_status_checks" for c in x["parameters"]["required_status_checks"]]
        self.assertEqual(ctx, ["PR Conventions", "Secret scan"])
```

- [ ] **Step 2: Write `roadmap.golden.md`** from the block above. **Step 3: Run to verify failure.**
- [ ] **Step 4: Write the six templates.** **Step 5: Implement `render.py` and the `render` command.**
- [ ] **Step 6: Run** — Expected: 12 tests, OK.
- [ ] **Step 7: Commit and push** — `git commit -m "feat(tool): render the roadmap and project templates"`

---

### Task 9: Readiness check, files

**Files:**
- Create: `scaffold/firstsession/sections.py`, `scaffold/firstsession/markers.py`, `scaffold/firstsession/check_files.py`, `scaffold/firstsession/git.py`, `scaffold/dev/tests/fixtures/docs/` (`README.md`, `LICENSE`, `PRODUCT.md`, `adr.md`, `AGENTS.md`, `CLAUDE.md`, `copilot-instructions.md`)
- Modify: `scaffold/dev/tests/helpers.py`
- Test: `scaffold/dev/tests/test_sections.py`, `scaffold/dev/tests/test_markers.py`, `scaffold/dev/tests/test_check_files.py`

**Interfaces:**
- Consumes: `Deliverable` registry, `render`, `state`.
- Produces:

```python
# sections.py
REQUIRED: dict[str, dict[str, tuple[str, ...]]]        # document key -> section key -> heading keywords
def missing_sections(markdown: str, required: Mapping[str, tuple[str, ...]]) -> list[str]

# markers.py
BANNER_BEGIN = "<!-- scaffold:banner -->"; BANNER_END = "<!-- scaffold:banner-end -->"
def find_markers(text: str) -> list[tuple[int, str]]   # (1-based line number, line); banner lines are not markers
def strip_banner(text: str) -> str                     # removes the banner block and the blank line after it
def fixed_chunks(template_text: str) -> list[str]      # stripped text between scaffold:write lines, empties dropped

# check_files.py  (Status and Result are defined here and re-exported by check.py in Task 10)
class Status(Enum): PASS = "PASS"; FAIL = "FAIL"; NOT_AVAILABLE = "NOT AVAILABLE"; UNVERIFIED = "UNVERIFIED"; CONFIRMED = "CONFIRMED BY OWNER"
@dataclass(frozen=True)
class Result: id: str; status: Status; detail: str
def check_files(paths: Paths, m: Manifest | None, repo: RepoIdentity, lock: Lock,
                unavailable: dict[str, str], tracked: list[str]) -> list[Result]     # one Result per F- item, registry order

# git.py  (Task 11 adds to this class)
class Git:
    def __init__(self, root: Path)
    def run(self, *args: str) -> subprocess.CompletedProcess      # text mode, never raises on a non-zero exit
    def ls_files(self) -> list[str]

# helpers.py
def write_valid_docs(p: Paths) -> None     # copies fixtures/docs into place, keeps the banner at the top of AGENTS.md,
                                           # and replaces every scaffold:write line in the installed templates with "Written for the test."
```

A marker is a line matching `<!--\s*scaffold:` or `^\s*#\s*scaffold:`. Plain text such as `feat(scaffold): x` is not a marker.

Section recognition: only ATX headings outside fenced code blocks count. A keyword matches a heading case-insensitively and must not be preceded or followed by a letter. A section's content is everything up to the next heading of the same or a higher level, subsections included, and must hold at least one non-blank line that is not a heading.

`REQUIRED`:

| Document | Section | Heading keywords |
| :--- | :--- | :--- |
| `product` | `problem` | problem, pain, why |
| | `users` | user, users, audience, customer, customers, who |
| | `scope` | model, scope, strategy, edition, editions, includes |
| | `guarantees` | guarantee, guarantees, invariant, invariants, non-negotiable, principle, principles |
| | `architecture` | architecture, data model, design |
| | `non-goals` | non-goal, non-goals, out of scope, not building |
| `adr` | `context` | context, background |
| | `decision` | decision |
| | `alternatives` | alternative, alternatives, considered, rejected, options |
| | `consequences` | consequence, consequences, trade-off, trade-offs, tradeoffs |
| | `review` | review, challenge |
| `agents` | `architecture` | architecture, boundary, boundaries |
| | `invariants` | invariant, invariants, non-negotiable, guarantees |
| | `discipline` | discipline, codegen, hygiene, verification, engineering, conventions |
| | `workflow` | git, branch, branching, pull request |
| `readme` | `why` | why, problem, motivation, about |
| | `architecture` | architecture |
| | `capabilities` | capability, capabilities, features, scope |
| | `stack` | stack, technology, technologies, built with |
| | `documentation` | documentation, docs |
| | `license` | license, licence |

What each item requires. Every item whose file contains a marker fails with `has unwritten sections`, whatever else holds.

| ID | Passes when |
| :--- | :--- |
| `F-README` | `README.md` has every `readme` section |
| `F-LICENSE` | `LICENSE` exists and is not empty; or the manifest's license is `proprietary` |
| `F-PRODUCT` | `docs/PRODUCT.md` has every `product` section |
| `F-ADR` | exactly one `docs/adr/0001-*.md`; among its first 20 lines, one has the word `Status`, one `Date` and one `Decision`, each with a colon later on the same line; every `adr` section; at least three table rows that contain an `http` link |
| `F-ROADMAP` | the lock has the milestone and every phase and issue of the manifest, and `docs/ROADMAP.md` equals `roadmap(m, repo, lock)` after normalising line endings |
| `F-AGENTS` | `AGENTS.md` without its banner has every `agents` section and mentions `docs/PRODUCT.md`, `docs/ROADMAP.md`, `docs/adr/`, `CONTRIBUTING.md` and `SECURITY.md` |
| `F-CLAUDE` | `CLAUDE.md` has a line that is exactly `@AGENTS.md` |
| `F-COPILOT` | `.github/copilot-instructions.md` mentions `AGENTS.md` and has at least three non-blank lines |
| `F-CONTRIBUTING`, `F-SECURITY`, `F-PR-TEMPLATE` | the file exists and contains every fixed chunk of its template after `fill` |
| `F-CODEOWNERS` | `.github/CODEOWNERS` equals the rendered template |
| `F-ISSUE-TEMPLATES` | `config.yml` and `bug_report.yml` equal their rendered templates, and `feature_request.yml` matches its shipped hash |
| `F-PR-CONVENTIONS`, `F-SECRET-SCAN`, `F-DEPENDABOT` | the file matches its hash in `shipped.sha256` |
| `F-CODEQL` | available: the file matches its hash. Listed in `unavailable`: `NOT AVAILABLE` with the reason when the file is absent, `FAIL` with "remove it, code scanning cannot run here" when present |
| `F-HYGIENE` | `.editorconfig`, `.gitattributes` and `.gitignore` exist |
| `F-MARKERS` | no tracked file outside `scaffold/` contains a marker; the detail lists `path:line` for each |
| `F-PATHS` | every tracked path is a root `*.md`, `LICENSE` or `LICENSE.*`, one of the three hygiene dotfiles, under `docs/`, under `scaffold/`, or under `.github/`; and under `.github/workflows/` only the four shipped workflow names |

Items that need the manifest fail with `no roadmap manifest yet` when `m` is `None`.

The fixture docs describe Lendwell in a few lines per section and are written to pass every row above. `fixtures/docs/adr.md` is installed as `docs/adr/0001-stack.md`.

- [ ] **Step 1: Write the failing tests**

```python
class Sections(unittest.TestCase):
    REQ = {"problem": ("problem",), "users": ("who", "users")}
    def test_found(self):
        self.assertEqual(missing_sections("## The Problem\ntext\n## Who it is for\ntext\n", self.REQ), [])
    def test_heading_in_a_code_fence_does_not_count(self):
        self.assertEqual(missing_sections("```\n## Problem\n```\ntext\n## Users\nx\n", self.REQ), ["problem"])
    def test_empty_section_is_missing(self):
        self.assertEqual(missing_sections("## Problem\n\n## Users\nx\n", self.REQ), ["problem"])
    def test_subsection_content_counts(self):
        self.assertEqual(missing_sections("## Problem\n### Detail\ntext\n## Users\nx\n", self.REQ), [])
    def test_keyword_needs_a_word_boundary(self):
        self.assertEqual(missing_sections("## Problem\nx\n## Whole design\nx\n", self.REQ), ["users"])
    def test_baas_headings_are_recognised(self):
        doc = "".join(f"## {h}\nx\n" for h in ["1. Problem Statement", "2. Target Users", "3. Product Model (Open-Core Strategy)",
              "4. Five Non-Negotiable Financial Guarantees", "5. System Architecture & Canonical Data Model", "6. Explicit Non-Goals for `v1.0.0`"])
        self.assertEqual(missing_sections(doc, REQUIRED["product"]), [])

class Markers(unittest.TestCase):
    def test_find(self):
        text = "a\n<!-- scaffold:write documents.md#x -->\nfeat(scaffold): y\n# scaffold: z\n"
        self.assertEqual([n for n, _ in find_markers(text)], [2, 4])
    def test_banner_is_not_a_marker_and_can_be_stripped(self):
        text = f"{BANNER_BEGIN}\n# First session pending\n{BANNER_END}\n\n# Lendwell agents\n"
        self.assertEqual(find_markers(text), []); self.assertEqual(strip_banner(text), "# Lendwell agents\n")
    def test_fixed_chunks(self):
        self.assertEqual(fixed_chunks("A\n\n<!-- scaffold:write s.md#a -->\n\nB\nC\n<!-- scaffold:write s.md#b -->\n"), ["A", "B\nC"])

class CheckFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.p = make_instance(Path(self.tmp.name))
        self.m = fixture_manifest(); self.lock = LOCK; self.unavailable = {}
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest)
        render_all(self.m, REPO, self.lock, self.p); write_valid_docs(self.p)
        Git(self.p.root).run("add", "-A")
    def tearDown(self): self.tmp.cleanup()
    def status(self, id): return {r.id: r for r in self.results()}[id].status
    def results(self):
        return check_files(self.p, self.m, REPO, self.lock, self.unavailable, Git(self.p.root).ls_files())

    def test_a_valid_instance_passes_every_file_item(self):
        self.assertEqual([r for r in self.results() if r.status is not Status.PASS], [])
        self.assertEqual([r.id for r in self.results()], [d.id for d in DELIVERABLES if d.group == "files"])

    def test_missing_section_names_it(self):
        path = self.p.root / "docs/PRODUCT.md"; path.write_text(re.sub(r"(?ms)^## Non-Goals.*?(?=^## |\Z)", "", path.read_text()))
        r = {x.id: x for x in self.results()}["F-PRODUCT"]
        self.assertEqual(r.status, Status.FAIL); self.assertIn("non-goals", r.detail)

    def test_marker_fails_the_file_and_is_located(self):
        (self.p.root / "SECURITY.md").write_text("x\n<!-- scaffold:write documents.md#security-intro -->\n")
        self.assertEqual(self.status("F-SECURITY"), Status.FAIL)
        self.assertIn("SECURITY.md:2", {x.id: x for x in self.results()}["F-MARKERS"].detail)

    def test_edited_fixed_text_fails(self):
        path = self.p.root / "CONTRIBUTING.md"; path.write_text(path.read_text().replace("`feat`", "`feature`"))
        self.assertEqual(self.status("F-CONTRIBUTING"), Status.FAIL)

    def test_modified_shipped_workflow_fails(self):
        with (self.p.root / ".github/workflows/pr-conventions.yml").open("a") as f: f.write("# edit\n")
        self.assertEqual(self.status("F-PR-CONVENTIONS"), Status.FAIL)

    def test_paths(self):
        for bad in ["src/main.py", ".github/workflows/ci.yml", "Makefile", "package.json"]:
            with self.subTest(bad):
                r = [x for x in check_files(self.p, self.m, REPO, self.lock, {}, Git(self.p.root).ls_files() + [bad]) if x.id == "F-PATHS"][0]
                self.assertEqual(r.status, Status.FAIL); self.assertIn(bad, r.detail)
        ok = check_files(self.p, self.m, REPO, self.lock, {}, Git(self.p.root).ls_files() + ["docs/img/arch.png", "LICENSE.txt"])
        self.assertEqual([x for x in ok if x.id == "F-PATHS"][0].status, Status.PASS)

    def test_template_tree_itself_is_within_the_allowed_paths(self):
        root = Path(__file__).resolve().parents[3]
        r = [x for x in check_files(Paths(root), None, REPO, Lock(), {}, Git(root).ls_files()) if x.id == "F-PATHS"][0]
        self.assertEqual(r.status, Status.PASS)

    def test_license_may_be_absent_for_a_proprietary_project(self):
        (self.p.root / "LICENSE").unlink(); self.assertEqual(self.status("F-LICENSE"), Status.FAIL)
        self.m = dataclasses.replace(self.m, project=dataclasses.replace(self.m.project, license="proprietary"))
        self.assertEqual(self.status("F-LICENSE"), Status.PASS)

    def test_adr_rules(self):
        adr = self.p.root / "docs/adr/0001-stack.md"; original = adr.read_text()
        adr.write_text(original.replace("Status", "State")); self.assertEqual(self.status("F-ADR"), Status.FAIL)
        adr.write_text(re.sub(r"(?m)^\|.*https?://.*\|\n", "", original, count=1)); self.assertEqual(self.status("F-ADR"), Status.FAIL)
        adr.write_text(original); (self.p.root / "docs/adr/0001-other.md").write_text(original)
        self.assertEqual(self.status("F-ADR"), Status.FAIL)

    def test_roadmap_must_match_and_issues_must_exist(self):
        (self.p.root / "docs/ROADMAP.md").write_text("stale"); self.assertEqual(self.status("F-ROADMAP"), Status.FAIL)
        self.lock = Lock(); render_all(self.m, REPO, self.lock, self.p); self.assertEqual(self.status("F-ROADMAP"), Status.FAIL)

    def test_codeql_when_code_scanning_is_unavailable(self):
        self.unavailable = {"F-CODEQL": "Code Security must be enabled"}
        self.assertEqual(self.status("F-CODEQL"), Status.FAIL)
        (self.p.root / ".github/workflows/codeql.yml").unlink()
        r = {x.id: x for x in self.results()}["F-CODEQL"]
        self.assertEqual((r.status, r.detail), (Status.NOT_AVAILABLE, "Code Security must be enabled"))

    def test_no_manifest_yet(self):
        self.m = None; self.assertEqual(self.status("F-ROADMAP"), Status.FAIL)

    def test_banner_alone_is_not_an_agent_guide(self):
        (self.p.root / "AGENTS.md").write_text((Path(__file__).resolve().parents[3] / "AGENTS.md").read_text())
        self.assertEqual(self.status("F-AGENTS"), Status.FAIL)
```

- [ ] **Step 2: Write the fixture docs and `write_valid_docs`.** **Step 3: Run to verify failure.**
- [ ] **Step 4: Implement `sections.py`, `markers.py`, `git.py`, `check_files.py`.**
- [ ] **Step 5: Run** — Expected: 22 tests, OK.
- [ ] **Step 6: Check the vocabulary against real documents.** Clone `https://github.com/edward-sf/baas.to` at `a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e` into the scratchpad and run `missing_sections` on its `README.md`, `docs/PRODUCT.md`, `AGENTS.md` and `docs/adr/0001-go-pgx-river-stack.md`. Expected: nothing missing for the first three; for the ADR exactly `alternatives` and `review`, which the Scaffold spec adds. Any other gap means the keyword table is too narrow: widen it and add the heading to `test_baas_headings_are_recognised`.
- [ ] **Step 7: Commit and push** — `git commit -m "feat(tool): check the file deliverables"`

---

### Task 10: Readiness check, GitHub and process items, report and the `check` command

**Files:**
- Create: `scaffold/firstsession/check_github.py`, `scaffold/firstsession/check.py`, `scaffold/firstsession/report.py`
- Modify: `scaffold/firstsession/cli.py`
- Test: `scaffold/dev/tests/test_check_github.py`, `scaffold/dev/tests/test_check.py`

**Interfaces:**
- Consumes: `Status`, `Result`, `check_files` (Task 9); `desired`, `state`, `GitHub`.
- Produces:

```python
# check_github.py
def check_process(approvals: Approvals) -> list[Result]                       # P-GATE-1, P-GATE-2
def check_github(gh: GitHub | None, m: Manifest | None, repo: RepoIdentity, lock: Lock,
                 unavailable: dict[str, str], pr: int | None) -> list[Result]  # one per G- item, registry order

# check.py
def run(paths: Paths, gh: GitHub | None, *, pr: int | None = None) -> list[Result]   # exactly one Result per DELIVERABLES entry, in order
def exit_code(results: list[Result]) -> int        # 1 if any FAIL, else 0
def blocking(results: list[Result]) -> list[Result]   # FAIL and UNVERIFIED results

# report.py
def summary(results: list[Result]) -> str          # "29 passed, 1 failed, 0 not available, 2 unverified, 3 confirmed by owner"
def text(results: list[Result], repo: RepoIdentity) -> str
def markdown(results: list[Result], repo: RepoIdentity) -> str
```

`run` loads the manifest (a missing or invalid one becomes `None`), lock, approvals and unavailable; takes the tracked files from `Git(paths.root).ls_files()`; calls the three checkers; then overlays confirmations: a result that is `UNVERIFIED` and whose ID has a recorded confirmation becomes `CONFIRMED` with detail `<by>: "<text>"`. No other status is changed by a confirmation. `pr` defaults to `lock.pr`.

Reading rules shared by the G- items:

- `gh is None`, or `GhMissing`/`GhError` on the first request: every G- item is `UNVERIFIED` with detail `GitHub could not be reached`.
- A read answered 401 or 403: `UNVERIFIED`, detail `could not read (HTTP <status>); the owner must confirm`.
- "Admin read" is demonstrated when `GET ""` returns a non-null `security_and_analysis`. A 404 on a settings read is `FAIL` when admin read is demonstrated and `UNVERIFIED` otherwise.
- An ID listed in `unavailable` whose feature still reads as off or unreadable is `NOT AVAILABLE` with the stored reason.
- Items that need the manifest or lock fail with `no roadmap manifest yet` or `not created yet`.

| ID | Passes when |
| :--- | :--- |
| `P-GATE-1`, `P-GATE-2` | the gate has a recorded approval; detail is `<by>: "<text>"` |
| `G-LABELS` | every desired label exists with its description |
| `G-MILESTONE` | the locked milestone exists, is titled `v1.0.0` and has the manifest's description |
| `G-EPICS` | every phase's locked issue has the desired title, body and milestone, and at least the desired labels |
| `G-SUB-ISSUES` | the same for every sub-issue, and each is listed under its epic by `issues/<epic>/sub_issues` |
| `G-SCAFFOLD-ISSUE` | the issue locked as `scaffold` is linked under the `v0.1.0` epic |
| `G-RULESET` | a ruleset named `Protect main` is `active`, includes `~DEFAULT_BRANCH` or `refs/heads/<default branch>`, and has the rules `deletion`, `non_fast_forward`, `required_linear_history`, a `pull_request` rule with thread resolution on and the manifest's approval count, and `required_status_checks` that is strict and includes both required contexts. The detail names the first thing missing |
| `G-MERGE-SETTINGS` | every key of `MERGE_SETTINGS` has its value; all-null fields are `UNVERIFIED` |
| `G-SECRET-SCANNING`, `G-PUSH-PROTECTION`, `G-DEPENDABOT-UPDATES` | the matching `security_and_analysis` status is `enabled`; a null `security_and_analysis` is `UNVERIFIED` |
| `G-DEPENDABOT-ALERTS` | `GET vulnerability-alerts` answers 204 |
| `G-VULN-REPORTING` | `enabled` is true; on a private repository it is `NOT AVAILABLE` |
| `G-PR` | the recorded pull request is open, its head branch matches `^docs/[a-z0-9][a-z0-9._-]*$` and its title matches `^docs(\([a-z0-9._-]+\))?!?: .+`. With no number recorded: `FAIL`, detail `no docs pull request recorded; open it, then run: scaffold/first-session record pr <number>`. With a non-conforming head branch: `FAIL`, detail ``head branch "<ref>" does not conform; the owner can create a conforming branch from it with: gh api -X POST repos/{o}/{r}/git/refs -f ref=refs/heads/docs/first-session -f sha=<head sha> and open the pull request from docs/first-session`` |

`report.text` groups by `Process`, `Files`, `GitHub`, one line per result as `  <STATUS padded to 18>  <ID>  <title> — <detail>` (the dash and detail omitted when the detail is empty), and ends with `Summary: <summary>`. `report.markdown` is a `### First-session readiness` heading, the summary line, and one table with columns Result, ID, Deliverable, Detail.

CLI `check [--pr N] [--format text|markdown]`: exit 2 when not initialised. Always builds a `GitHub` for the repository; `check_github` turns an unreachable GitHub into `UNVERIFIED` results. Prints the report in the chosen format (default text), appends the markdown report to the file named by `$GITHUB_STEP_SUMMARY` when that is set, and returns `exit_code`.

- [ ] **Step 1: Write the failing tests**

```python
class CheckGitHub(unittest.TestCase):
    def setUp(self):                    # shared by both classes through a mixin
        self.tmp = tempfile.TemporaryDirectory(); self.p = make_instance(Path(self.tmp.name))
        self.m = fixture_manifest(); self.repo = REPO; self.fake = FakeGitHub()
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest)
        (self.p.root / "docs/adr").mkdir(parents=True); (self.p.root / "docs/adr/0001-stack.md").write_text("x")
        main(["record", "gate", "2", "--text", "Approved."], paths=self.p)
        reconcile(client(self.fake), self.m, self.repo, self.p, dry_run=False)
        self.lock = load_lock(self.p); render_all(self.m, self.repo, self.lock, self.p); write_valid_docs(self.p)
        self.fake.add_pull(6, "docs: establish product spec and roadmap", "docs/first-session")
        Git(self.p.root).run("add", "-A")
    def tearDown(self): self.tmp.cleanup()
    def res(self, **kw):
        return {r.id: r for r in check_github(kw.get("gh", client(self.fake)), self.m, self.repo, self.lock, kw.get("unavailable", {}), kw.get("pr", 6))}

    def test_fully_applied_repo_passes(self):
        self.assertEqual([r for r in self.res().values() if r.status is not Status.PASS], [])

    def test_no_github(self):
        self.assertEqual({r.status for r in self.res(gh=None).values()}, {Status.UNVERIFIED})

    def test_drift_is_a_failure(self):
        self.fake.issues[3]["body"] = "edited"; self.assertEqual(self.res()["G-SUB-ISSUES"].status, Status.FAIL)
        self.fake.labels["area:booking"]["description"] = "x"; self.assertEqual(self.res()["G-LABELS"].status, Status.FAIL)

    def test_unlinked_sub_issue(self):
        self.fake.sub_issues[1].remove(2)
        self.assertEqual((self.res()["G-SUB-ISSUES"].status, self.res()["G-SCAFFOLD-ISSUE"].status), (Status.FAIL, Status.FAIL))

    def test_ruleset_detail_names_what_is_missing(self):
        self.fake.rulesets[1]["rules"] = [r for r in self.fake.rulesets[1]["rules"] if r["type"] != "required_linear_history"]
        r = self.res()["G-RULESET"]; self.assertEqual(r.status, Status.FAIL); self.assertIn("required_linear_history", r.detail)

    def test_refused_read_is_unverified(self):
        self.fake.refuse.add(("GET", "vulnerability-alerts"))
        self.assertEqual(self.res()["G-DEPENDABOT-ALERTS"].status, Status.UNVERIFIED)

    def test_404_depends_on_admin_read(self):
        self.fake.vulnerability_alerts = False
        self.assertEqual(self.res()["G-DEPENDABOT-ALERTS"].status, Status.FAIL)
        self.fake.admin = False
        r = self.res()
        self.assertEqual(r["G-DEPENDABOT-ALERTS"].status, Status.UNVERIFIED)
        self.assertEqual(r["G-MERGE-SETTINGS"].status, Status.UNVERIFIED)
        self.assertEqual(r["G-SECRET-SCANNING"].status, Status.UNVERIFIED)
        self.assertEqual(r["G-RULESET"].status, Status.PASS)

    def test_unavailable_features(self):
        self.repo = RepoIdentity("octo", "demo", True, "main"); self.fake.private = True
        self.fake.repo_settings["security_and_analysis"]["secret_scanning"]["status"] = "disabled"
        r = self.res(unavailable={"G-SECRET-SCANNING": "Secret scanning is not available for this repository."})
        self.assertEqual(r["G-SECRET-SCANNING"].status, Status.NOT_AVAILABLE)
        self.assertEqual(r["G-VULN-REPORTING"].status, Status.NOT_AVAILABLE)

    def test_pr_rules(self):
        self.assertEqual(self.res(pr=None)["G-PR"].status, Status.FAIL)
        self.fake.pulls[6]["head"]["ref"] = "claude/focused-goodall-ubvycr"
        r = self.res()["G-PR"]; self.assertEqual(r.status, Status.FAIL)
        self.assertIn("git/refs", r.detail); self.assertIn(self.fake.pulls[6]["head"]["sha"], r.detail)
        self.fake.pulls[6]["head"]["ref"] = "docs/first-session"; self.fake.pulls[6]["title"] = "Add docs"
        self.assertEqual(self.res()["G-PR"].status, Status.FAIL)

class Check(unittest.TestCase):
    def test_one_result_per_deliverable_in_order(self):
        self.assertEqual([r.id for r in run(self.p, client(self.fake))], [d.id for d in DELIVERABLES])

    def test_gates(self):
        ids = {r.id: r.status for r in run(self.p, client(self.fake))}
        self.assertEqual((ids["P-GATE-1"], ids["P-GATE-2"]), (Status.FAIL, Status.PASS))

    def test_confirmation_upgrades_only_unverified(self):
        self.fake.refuse.add(("GET", "vulnerability-alerts")); self.fake.labels.pop("epic")
        main(["record", "confirm", "G-DEPENDABOT-ALERTS", "--text", "It is on."], paths=self.p)
        main(["record", "confirm", "G-LABELS", "--text", "Trust me."], paths=self.p)
        ids = {r.id: r for r in run(self.p, client(self.fake))}
        self.assertEqual(ids["G-DEPENDABOT-ALERTS"].status, Status.CONFIRMED)
        self.assertIn("It is on.", ids["G-DEPENDABOT-ALERTS"].detail)
        self.assertEqual(ids["G-LABELS"].status, Status.FAIL)

    def test_exit_code_and_blocking(self):
        r = [Result("F-README", Status.PASS, ""), Result("G-RULESET", Status.UNVERIFIED, "x"), Result("G-PR", Status.NOT_AVAILABLE, "y")]
        self.assertEqual((exit_code(r), [b.id for b in blocking(r)]), (0, ["G-RULESET"]))
        self.assertEqual(exit_code(r + [Result("F-ADR", Status.FAIL, "z")]), 1)

    def test_summary_and_reports(self):
        r = [Result("F-README", Status.PASS, ""), Result("F-ADR", Status.FAIL, "no section: review"),
             Result("G-RULESET", Status.UNVERIFIED, "x"), Result("G-LABELS", Status.CONFIRMED, 'octo: "ok"')]
        self.assertEqual(summary(r), "1 passed, 1 failed, 0 not available, 1 unverified, 1 confirmed by owner")
        t = text(r, REPO); self.assertIn("Stack decision (ADR-0001) — no section: review", t); self.assertIn("Summary: 1 passed", t)
        self.assertEqual(markdown(r, REPO).count("\n| "), 5)          # header row plus four results

    def test_cli_check(self):
        with tempfile.TemporaryDirectory() as d:
            step = Path(d) / "summary.md"
            with unittest.mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(step)}), contextlib.redirect_stdout(io.StringIO()) as out:
                code = main(["check", "--pr", "6"], paths=self.p, runner=self.fake.runner)
            self.assertEqual(code, 1); self.assertIn("P-GATE-1", out.getvalue())
            self.assertIn("### First-session readiness", step.read_text())
```

- [ ] **Step 2: Run to verify failure.** **Step 3: Implement.** **Step 4: Run** — Expected: 15 tests, OK; then the whole suite.
- [ ] **Step 5: Commit and push** — `git commit -m "feat(tool): check GitHub state, report results and add the check command"`

---

### Task 11: `init` and `finish`

**Files:**
- Create: `scaffold/firstsession/lifecycle.py`
- Modify: `scaffold/firstsession/git.py`, `scaffold/firstsession/cli.py`
- Test: `scaffold/dev/tests/test_git.py`, `scaffold/dev/tests/test_lifecycle.py`

**Interfaces:**
- Consumes: `check.run`, `check.blocking`, `report.markdown`, `markers.strip_banner`, `markers.find_markers`, `state`.
- Produces:

```python
# git.py  (added to the class from Task 9)
class Git:
    def is_clean(self) -> bool                                    # `git status --porcelain` is empty
    def origin(self) -> tuple[str, str] | None                    # (owner, repo) from the origin URL
    def can_push(self) -> tuple[bool, str]                        # `git push --dry-run origin HEAD:refs/heads/first-session-access-check`
def parse_remote(url: str) -> tuple[str, str] | None

# lifecycle.py
def init(paths: Paths, runner: Runner, env: Mapping[str, str]) -> int
def finish(paths: Paths, runner: Runner) -> int
```

`parse_remote` accepts `https://github.com/o/r`, `https://github.com/o/r.git`, `git@github.com:o/r.git` and `ssh://git@github.com/o/r.git`, and returns `None` for anything else.

`init`:

1. The repository is `env["GH_REPO"]` (`owner/name`) when set, otherwise `Git.origin()`. Neither: exit 2, `cannot tell which GitHub repository this is; set GH_REPO=owner/name`.
2. `GET ""`. `GhMissing`: exit 2, `the GitHub CLI (gh) is not installed`. `GhError` or a refused or 404 answer: exit 2, `gh cannot read <owner>/<name>; sign in with gh auth login or give this agent access to the repository`.
3. `is_template` true: exit 2, `this is the Scaffold template itself; create a repository from it and run the first session there`.
4. Collect every remaining problem, then exit 2 listing them all if there is any, having changed nothing:
   - `default_branch` is not `main`: `the default branch is "<name>"; the conventions and workflows here expect "main" — rename it under Settings → Branches`
   - `has_issues` is false: `issues are turned off; turn them on under Settings → General → Features`
   - `can_push()` is false: `this agent cannot push to the repository: <first line of git's message>; give its credential write access`
5. Otherwise remove `scaffold/dev/`, create `scaffold/session/`, save the identity, and print the repository, whether it is public or private, and `Next: read Stage 1 in scaffold/PLAYBOOK.md.` Exit 0. Running it again is harmless.

`finish`:

1. Exit 2 if not initialised. Exit 1 with `commit or discard your changes first` if the working tree is not clean.
2. Run the check. If `blocking` is non-empty, print each as `<STATUS>  <ID>  <detail>`, then `finish refused: nothing was removed`, and exit 1.
3. Keep `report.markdown` in memory. `git rm -r -q scaffold`; write `AGENTS.md` without its banner and `git add` it.
4. If any tracked file still has a marker, run `git reset -q --hard`, print the locations and exit 1.
5. Commit `chore: remove first-session scaffold`. Then `git rm -q .github/workflows/first-session.yml` and commit `ci: remove first-session workflow`.
6. Print the markdown report, then:

```
Scaffold is removed in two commits. Push them, then update the pull request body with the report above.
If the push is refused because it changes a workflow file, run:
    git reset --hard HEAD~1 && git push
and ask the owner to delete .github/workflows/first-session.yml on this branch.
```

All imports in `cli.py` and `lifecycle.py` are at module top, because `finish` deletes the package it is running from.

CLI: `init` and `finish` call these with `os.environ`.

- [ ] **Step 1: Write the failing tests**

```python
class Remote(unittest.TestCase):
    def test_parse(self):
        for url in ["https://github.com/octo/demo", "https://github.com/octo/demo.git",
                    "git@github.com:octo/demo.git", "ssh://git@github.com/octo/demo.git"]:
            self.assertEqual(parse_remote(url), ("octo", "demo"), url)
        self.assertIsNone(parse_remote("/tmp/somewhere.git"))

class Init(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name) / "repo"; root.mkdir()
        self.p = make_instance(root); shutil.rmtree(self.p.session)
        self.p.dev.mkdir(); (self.p.dev / "README.md").write_text("dev")
        bare = Path(self.tmp.name) / "origin.git"; subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        g = Git(root); g.run("add", "-A"); g.run("commit", "-qm", "dev files"); g.run("remote", "add", "origin", str(bare))
    def tearDown(self): self.tmp.cleanup()
    def test_success(self):
        self.assertEqual(init(self.p, FakeGitHub().runner, {"GH_REPO": "octo/demo"}), 0)
        self.assertFalse(self.p.dev.exists())
        self.assertEqual(load_repo(self.p), RepoIdentity("octo", "demo", False, "main"))
        self.assertEqual(init(self.p, FakeGitHub().runner, {"GH_REPO": "octo/demo"}), 0)     # harmless twice

    def test_refuses_the_template_itself(self):
        self.assertEqual(init(self.p, FakeGitHub(is_template=True).runner, {"GH_REPO": "octo/demo"}), 2)
        self.assertTrue(self.p.dev.exists()); self.assertFalse(self.p.repo.exists())

    def test_reports_every_problem_and_changes_nothing(self):
        Git(self.p.root).run("remote", "set-url", "origin", "/nonexistent/remote.git")
        fake = FakeGitHub(default_branch="trunk", has_issues=False)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(init(self.p, fake.runner, {"GH_REPO": "octo/demo"}), 2)
        for expected in ['the default branch is "trunk"', "issues are turned off", "cannot push"]:
            self.assertIn(expected, err.getvalue())
        self.assertTrue(self.p.dev.exists())

    def test_unreadable_repository(self):
        fake = FakeGitHub(); fake.refuse.add(("GET", ""))
        self.assertEqual(init(self.p, fake.runner, {"GH_REPO": "octo/demo"}), 2)

    def test_no_repository_known(self):
        Git(self.p.root).run("remote", "set-url", "origin", "/tmp/x.git")
        self.assertEqual(init(self.p, FakeGitHub().runner, {}), 2)

class Finish(unittest.TestCase):
    def setUp(self):       # the Task 10 mixin's instance, then:
        super().setUp()
        main(["record", "gate", "1", "--text", "Approved."], paths=self.p); main(["record", "pr", "6"], paths=self.p)
        g = Git(self.p.root); g.run("add", "-A"); g.run("commit", "-qm", "docs: establish product spec and roadmap")
    def test_success_removes_scaffold_in_two_commits(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(finish(self.p, self.fake.runner), 0)
        g = Git(self.p.root)
        self.assertEqual(g.run("log", "-2", "--format=%s").stdout.split("\n")[:2],
                         ["ci: remove first-session workflow", "chore: remove first-session scaffold"])
        tracked = g.ls_files()
        self.assertFalse([t for t in tracked if t.startswith("scaffold/")])
        self.assertNotIn(".github/workflows/first-session.yml", tracked)
        agents = (self.p.root / "AGENTS.md").read_text()
        self.assertNotIn("scaffold:", agents); self.assertIn("Lendwell", agents)
        self.assertEqual(g.run("grep", "-l", "scaffold:", "--", ".").stdout, "")
        self.assertIn("### First-session readiness", out.getvalue()); self.assertIn("git reset --hard HEAD~1", out.getvalue())

    def test_refuses_a_dirty_tree(self):
        (self.p.root / "README.md").write_text("changed")
        self.assertEqual(finish(self.p, self.fake.runner), 1); self.assertTrue(self.p.scaffold.exists())

    def test_refuses_while_an_item_fails(self):
        self.fake.labels.pop("epic")
        self.assertEqual(finish(self.p, self.fake.runner), 1); self.assertTrue(self.p.scaffold.exists())

    def test_refuses_while_an_item_is_unverified_then_accepts_confirmation(self):
        self.fake.refuse.add(("GET", "vulnerability-alerts"))
        self.assertEqual(finish(self.p, self.fake.runner), 1); self.assertTrue(self.p.scaffold.exists())
        main(["record", "confirm", "G-DEPENDABOT-ALERTS", "--text", "It is on."], paths=self.p)
        Git(self.p.root).run("commit", "-qam", "docs: record owner confirmation")
        self.assertEqual(finish(self.p, self.fake.runner), 0)

    def test_not_available_does_not_block(self):
        self.fake.private = True; self.fake.private_vulnerability_reporting = False
        save_repo(self.p, RepoIdentity("octo", "demo", True, "main"))
        save_unavailable(self.p, {"F-CODEQL": "Code Security must be enabled"})
        g = Git(self.p.root); g.run("rm", "-q", ".github/workflows/codeql.yml"); g.run("add", "-A"); g.run("commit", "-qm", "ci: drop codeql")
        self.assertEqual(finish(self.p, self.fake.runner), 0)
```

- [ ] **Step 2: Run to verify failure.** **Step 3: Implement.** **Step 4: Run** — Expected: 11 tests, OK; then the whole suite.
- [ ] **Step 5: Commit and push** — `git commit -m "feat(tool): add init and finish"`

---

### Task 12: Deliverable specs

**Files:**
- Create: `scaffold/specs/brief.md`, `research.md`, `product.md`, `adr.md`, `roadmap.md`, `agents.md`, `documents.md`, `pr.md`
- Test: `scaffold/dev/tests/test_specs.py`

**Interfaces:**
- Consumes: `sections.REQUIRED`, `manifest.SCAFFOLD_GATES`, the marker references in Tasks 1 and 8.
- Produces: the heading anchors that markers point to: `agents.md#copilot-quick-reference`; `documents.md#contributing-branch-examples`, `#contributing-title-examples`, `#contributing-invariants`, `#contributing-compatibility`, `#security-intro`, `#security-invariants`, `#pr-template-invariants`.

Every spec has the same four parts: **Purpose** (one or two sentences), **Required content**, **The bar**, and **Example**, a short original one about Lendwell, a booking service for community tool libraries. A spec for a checked document also has **What the check looks for**, listing the heading keywords from `REQUIRED` for each section. Where `baas.to` has the document, a closing **See also** links to it at `https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/<path>` and says the link is optional reading.

Write for an agent reading at the moment it needs the spec: plain sentences, the reason behind each rule, no emphasis by capitals. Content each spec must carry:

| Spec | Content, with its source in the design |
| :--- | :--- |
| `brief.md` | Capturing the brief verbatim in `scaffold/session/brief.md`. What to ask and what not to: only what the brief leaves open and would change the product or the stack, one question at a time. The playback's five parts (§7 Stage 1). The fixed-or-open rule with both examples. What to do when the brief holds no product idea. |
| `research.md` | Choosing three to six production-grade peers, preferring open source. What to record per peer. The four synthesis questions. The sourcing rule: every claim links to a source opened in this session; with no web access, stop and tell the owner; a waiver is recorded as unverified. Identifying the stack's quality gates without installing anything. Notes go in `scaffold/session/research.md` (§7 Stage 2). |
| `product.md` | §8.1 in full. |
| `adr.md` | §8.2 in full: header fields, context with the peer table, decision by component, alternatives including the brief's own proposal, consequences, review notes. The challenge pass: who runs it, the seven questions, and that the ADR records what changed. What to present at Gate 1. |
| `roadmap.md` | §8.3 in full: phases as vertical slices, the final phase, horizons, the sub-issue rules. A reference for the manifest: every table and key, the validation rules from Task 3, and the complete Lendwell manifest from the test fixture as the example. The ten gates, one line each on what the criterion must commit the project to. How to preview with `render` and `plan`, and what to present at Gate 2. |
| `agents.md` | §8.4 for `AGENTS.md`, including keeping the banner at the top until `finish`. `CLAUDE.md`: the import line plus at most five Claude-specific notes. A section headed `Copilot quick reference`: what the short reference under the pointer must contain. |
| `documents.md` | One section per remaining written piece, headed exactly: `README`, `License`, `Hygiene files`, `Contributing branch examples`, `Contributing title examples`, `Contributing invariants`, `Contributing compatibility`, `Security intro`, `Security invariants`, `PR template invariants`. Content from §8.5, including that the README states the project's status and does not present planned capabilities as existing, and that the invariants in all three places come from the guarantees in `PRODUCT.md`. |
| `pr.md` | The branch and title rules for the docs PR, what to do when the harness assigns a non-conforming branch (§7 Stage 7), the PR body's structure, how to produce the report with `check --format markdown`, and that the agent never approves or merges. |

- [ ] **Step 1: Write the failing tests**

```python
SPECS = Path(__file__).resolve().parents[2] / "specs"
ROOT = Path(__file__).resolve().parents[3]

def anchors(path):                         # GitHub-style slugs of every heading
    return {re.sub(r"[^a-z0-9 -]", "", h.lower()).strip().replace(" ", "-")
            for h in re.findall(r"(?m)^#{1,6} (.+)$", path.read_text())}

class Specs(unittest.TestCase):
    def test_all_eight_exist_with_the_common_parts(self):
        for name in ["brief", "research", "product", "adr", "roadmap", "agents", "documents", "pr"]:
            text = (SPECS / f"{name}.md").read_text()
            for part in ["Purpose", "Required content", "The bar", "Example"]:
                self.assertIn(part, text, name)
            self.assertNotRegex(text, r"\b(TODO|TBD)\b", name)

    def test_every_marker_reference_resolves(self):
        refs = set()
        for f in [*(ROOT / "scaffold/templates").rglob("*"), ROOT / ".github/copilot-instructions.md"]:
            if f.is_file(): refs |= set(re.findall(r"scaffold:write (\S+)", f.read_text(errors="ignore")))
        self.assertEqual(len(refs), 8)
        for ref in refs:
            file, anchor = ref.split("#"); self.assertIn(anchor, anchors(SPECS / file), ref)

    def test_checked_documents_list_the_keywords_the_check_uses(self):
        for doc, spec in {"product": "product.md", "adr": "adr.md", "agents": "agents.md", "readme": "documents.md"}.items():
            text = (SPECS / spec).read_text().lower()
            for section, keywords in REQUIRED[doc].items():
                self.assertIn(keywords[0], text, f"{spec}: {section}")

    def test_adr_spec_has_the_seven_challenge_questions(self):
        text = (SPECS / "adr.md").read_text().lower()
        for phrase in ["two runtimes", "both be written", "peers manage without", "one vendor",
                       "target user operate", "contradict each other", "makes hard"]:
            self.assertIn(phrase, text)

    def test_roadmap_spec_names_every_gate_and_manifest_table(self):
        text = (SPECS / "roadmap.md").read_text()
        for gate in SCAFFOLD_GATES: self.assertIn(f"`{gate}`", text)
        for table in ["[project]", "[milestone]", "[[areas]]", "[[phases]]", "[[phases.issues]]",
                      "[phases.issues.gates]", "[release]", "[horizons]"]:
            self.assertIn(table, text)

    def test_roadmap_spec_example_is_a_valid_manifest(self):
        block = re.search(r"```toml\n(.*?)```", (SPECS / "roadmap.md").read_text(), re.S).group(1)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.toml"; p.write_text(block); self.assertEqual(load(p).project.name, "Lendwell")

    def test_baas_links_are_pinned(self):
        for f in SPECS.glob("*.md"):
            for url in re.findall(r"https://github\.com/edward-sf/baas\.to/\S+", f.read_text()):
                self.assertIn("/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/", url, f.name)

    def test_specs_stay_stack_neutral(self):
        for f in SPECS.glob("*.md"):
            self.assertNotRegex(f.read_text(), r"(?i)\b(stripe|webhook|ledger)\b", f.name)
```

- [ ] **Step 2: Run to verify failure.** **Step 3: Write the eight specs.** **Step 4: Run** — Expected: 8 tests, OK.
- [ ] **Step 5: Read each spec once as the agent that will use it.** For each, answer in one line: could I produce the deliverable from this alone, with no other file open? Fix any spec where the answer is no.
- [ ] **Step 6: Commit and push** — `git commit -m "docs(specs): add the deliverable specs"`

---

### Task 13: Playbook and Scaffold's own README

**Files:**
- Create: `scaffold/PLAYBOOK.md`
- Modify: `README.md`, `scaffold/dev/README.md`
- Test: `scaffold/dev/tests/test_playbook.py`

**Interfaces:**
- Consumes: every command from Tasks 4–11 and every spec from Task 12.

`scaffold/PLAYBOOK.md`, at most 220 lines:

- **Opening:** what the first session is, in three sentences, and the pipeline diagram from §7.
- **`## Rules`**, each with its reason:
  - Write no product code, build files or language CI in this session.
  - Stop at each gate until the owner approves, and record their words with `record gate`.
  - Never weaken, skip or edit a check or a shipped workflow to make it pass.
  - Never approve or merge the pull request, and never close or delete an issue.
  - Say plainly what you could not verify. Do not present an unverified setting as on.
  - Commit and push the session state after every stage.
- **`## Where am I?`:** run `scaffold/first-session check`; the first stage with a failing item is where to resume. If `scaffold/session/` does not exist, start at Stage 0.
- **Nine stage cards**, headed `## Stage 0: Start` through `## Stage 8: Finish`, each with the bold labels `Inputs:`, `Read:`, `Do:`, `Output:` and `Exit:`. `Read:` names one spec, or says "nothing". `Do:` carries the commands and steps of that stage from §7. `Exit:` names the check items that must pass or the approval that must be recorded.

| Stage | Read | Commands in Do | Exit |
| :--- | :--- | :--- | :--- |
| 0 Start | nothing | `init` | `init` exits 0 |
| 1 Brief | `specs/brief.md` | none | the owner confirms the playback |
| 2 Research | `specs/research.md` | none | `scaffold/session/research.md` holds the peers and the synthesis, every claim sourced |
| 3 Direction | `specs/product.md`, then `specs/adr.md` | `record gate 1` | `F-PRODUCT`, `F-ADR`, `P-GATE-1` |
| 4 Roadmap | `specs/roadmap.md` | `render`, `plan`, `record gate 2` | `plan` exits 0 and `P-GATE-2` |
| 5 Documents | `specs/agents.md`, then `specs/documents.md` | none | every `F-` item except `F-ROADMAP` |
| 6 GitHub setup | nothing | `apply`, `render` | `F-ROADMAP` and every `G-` item except `G-PR` passes, is not available, or is confirmed |
| 7 Docs PR | `specs/pr.md` | `record pr`, `check --format markdown` | `G-PR` |
| 8 Finish | nothing | `finish` | both commits are pushed and the PR body carries the final report |

- **`## When a step is refused`:** `apply` prints a command and a settings path for the owner; pass both on, and when the owner says it is done, run `check`. If the item is still unverified, record the owner's words with `record confirm`. Also the branch-name case and the workflow-file case from Stages 7 and 8.
- **`## When a feature is not available`:** what `NOT AVAILABLE` means, that code scanning's workflow is deleted when it cannot run, and that the gap is written into `SECURITY.md`.

`README.md` (Scaffold's own), keeping `<!-- scaffold:template-readme -->` as its first line: what Scaffold is in two sentences; `## Use it` with three steps (create a repository from the template; optionally replace this README with a short brief; open an agent session and state the idea, or say "run the first session"); `## What the first session delivers`, a short list linking to `scaffold/DELIVERABLES.md`; `## Requirements` (an agent that can run commands, `gh` signed in with write access to the repository, Python 3.11 or later); `## What it will not do` (product code, language CI, merging); `## Working on Scaffold itself`, pointing to `scaffold/dev/README.md`.

`scaffold/dev/README.md`: layout of `scaffold/`, how to run the tests, the conventions Scaffold follows for its own PRs, how to run a rehearsal (filled in by Task 14), and the "What this credential could do" notes from Task 1.

- [ ] **Step 1: Write the failing tests**

```python
PB = Path(__file__).resolve().parents[2] / "PLAYBOOK.md"

class Playbook(unittest.TestCase):
    def setUp(self): self.text = PB.read_text()
    def cards(self):
        parts = re.split(r"(?m)^## (Stage \d: .+)$", self.text)[1:]
        return {parts[i]: parts[i + 1].split("\n## ")[0] for i in range(0, len(parts), 2)}

    def test_is_short(self): self.assertLessEqual(len(self.text.splitlines()), 220)

    def test_nine_stage_cards_with_the_five_labels(self):
        cards = self.cards()
        self.assertEqual([c.split(":")[0] for c in cards], [f"Stage {n}" for n in range(9)])
        for name, body in cards.items():
            for label in ["**Inputs:**", "**Read:**", "**Do:**", "**Output:**", "**Exit:**"]:
                self.assertIn(label, body, name)

    def test_each_stage_reads_an_existing_spec(self):
        for ref in re.findall(r"`(specs/[a-z]+\.md)`", self.text):
            self.assertTrue((PB.parent / ref).exists(), ref)
        self.assertEqual(len(set(re.findall(r"`specs/([a-z]+)\.md`", self.text))), 8)

    def test_every_command_is_named(self):
        for cmd in ["init", "plan", "apply", "render", "check", "finish", "record gate 1", "record gate 2",
                    "record confirm", "record pr"]:
            self.assertIn(f"scaffold/first-session {cmd}", self.text, cmd)

    def test_rules_are_present(self):
        for phrase in ["product code", "never approve or merge", "could not verify", "weaken"]:
            self.assertIn(phrase, self.text.lower())

    def test_exit_conditions_name_real_items(self):
        for id in re.findall(r"`([PFG]-[A-Z0-9-]+)`", self.text):
            by_id(id)

class Readmes(unittest.TestCase):
    def test_scaffold_readme(self):
        text = (PB.parents[1] / "README.md").read_text()
        self.assertTrue(text.startswith("<!-- scaffold:template-readme -->\n"))
        for part in ["## Use it", "## What the first session delivers", "## Requirements", "scaffold/DELIVERABLES.md", "Python 3.11"]:
            self.assertIn(part, text)
```

- [ ] **Step 2: Run to verify failure.** **Step 3: Write the playbook and both READMEs.** **Step 4: Run** — Expected: 7 tests, OK.
- [ ] **Step 5: Commit and push** — `git commit -m "docs: add the first-session playbook and Scaffold's README"`

---

### Task 14: End-to-end run and the rehearsal harness

**Files:**
- Create: `scaffold/dev/rehearse`
- Modify: `scaffold/dev/README.md`
- Test: `scaffold/dev/tests/test_e2e.py`

**Interfaces:**
- Consumes: the whole tool, through the real entry point and the `gh` shim.
- Produces: `scaffold/dev/rehearse <dest> [--private] [--brief FILE]`, which builds a scratch instance and prints the environment to use.

`rehearse`: exports the template's files (tracked and untracked, not ignored) into `<dest>/repo`; if `--brief` is given, replaces `README.md` there with that file; runs `git init -b main`, commits `Initial commit`, creates the bare repository `<dest>/origin.git` and sets it as `origin`; writes `<dest>/gh-state.json` from `FakeGitHub(private=…).dump()`; and prints three `export` lines: `PATH` with this checkout's `scaffold/dev/fakegh` first, `FAKE_GH_STATE=<dest>/gh-state.json`, and `GH_REPO=octo/demo`. It refuses a destination inside the Scaffold checkout.

- [ ] **Step 1: Write the failing test**

```python
class EndToEnd(unittest.TestCase):
    def test_a_whole_first_session(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)
            subprocess.run([str(DEV / "rehearse"), str(dest)], check=True, capture_output=True)
            repo = dest / "repo"
            env = {**os.environ, "PATH": f"{DEV / 'fakegh'}{os.pathsep}{os.environ['PATH']}",
                   "FAKE_GH_STATE": str(dest / "gh-state.json"), "GH_REPO": "octo/demo"}
            def tool(*args):
                return subprocess.run([str(repo / "scaffold/first-session"), *args], cwd=repo, env=env, capture_output=True, text=True)
            def commit(msg): subprocess.run(["git", "add", "-A"], cwd=repo, check=True); subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True)

            self.assertEqual(tool("init").returncode, 0)
            self.assertFalse((repo / "scaffold/dev").exists())
            self.assertEqual(tool("check").returncode, 1)                      # nothing delivered yet
            shutil.copy(FIXTURES / "manifest.toml", repo / "scaffold/session/manifest.toml")
            self.assertEqual(tool("render").returncode, 0)
            write_valid_docs(Paths(repo))
            self.assertEqual(tool("record", "gate", "1", "--text", "Approved.").returncode, 0)
            self.assertEqual(tool("apply").returncode, 2)                      # Gate 2 not recorded
            self.assertIn("create  issue", tool("plan").stdout)
            self.assertEqual(tool("record", "gate", "2", "--text", "Approved.").returncode, 0)
            self.assertEqual(tool("apply").returncode, 0)
            self.assertEqual(tool("render").returncode, 0)
            state = FakeGitHub.load(json.loads((dest / "gh-state.json").read_text()))
            state.add_pull(6, "docs: establish product spec and roadmap", "docs/first-session")
            (dest / "gh-state.json").write_text(json.dumps(state.dump()))
            self.assertEqual(tool("record", "pr", "6").returncode, 0)
            commit("docs: establish product spec and roadmap")
            check = tool("check")
            self.assertEqual(check.returncode, 0, check.stdout)
            self.assertIn("35 passed, 0 failed", check.stdout)
            self.assertEqual(tool("finish").returncode, 0)
            tracked = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True).stdout.split()
            self.assertFalse([t for t in tracked if t.startswith("scaffold/") or t.endswith("first-session.yml")])
            self.assertEqual(subprocess.run(["git", "grep", "-l", "scaffold:"], cwd=repo, capture_output=True, text=True).stdout, "")

    def test_rehearse_refuses_a_destination_inside_the_checkout(self):
        self.assertNotEqual(subprocess.run([str(DEV / "rehearse"), str(DEV / "x")], capture_output=True).returncode, 0)
```

- [ ] **Step 2: Run to verify failure.** **Step 3: Write `rehearse`** (executable). **Step 4: Run** — Expected: 2 tests, OK; then `scaffold/dev/run-tests` for everything.
- [ ] **Step 5: Document rehearsals** in `scaffold/dev/README.md`: the command, the three exports, and that the fake accepts every write.
- [ ] **Step 6: Commit and push** — `git commit -m "test: add an end-to-end run and the rehearsal harness"`

---

### Task 15: Rehearsal with the `baas.to` seed

Tests the prose: whether an agent that has only the instance can follow the playbook, and whether the research stage confronts a proposed stack (§11.2).

**Files:**
- Create: `scaffold/dev/rehearsals/2026-12-09-baas-seed.md`
- Modify: whatever in `scaffold/PLAYBOOK.md` or `scaffold/specs/` the rehearsal shows to be unclear

- [ ] **Step 1: Prepare the instance.** Save the seed README with `git -C <baas.to clone> show 2307763:README.md > <scratchpad>/seed.md`, then `scaffold/dev/rehearse <scratchpad>/rehearsal-baas --brief <scratchpad>/seed.md`.

- [ ] **Step 2: Write the owner's standing answers** to `<scratchpad>/rehearsal-baas/owner.md`: the product is an open-source webhook hub for embedded finance teams; `v1.0.0` means a self-hostable release with documented guarantees; the listed stack is a proposal, not a requirement; MIT license; solo maintainer; the owner approves at both gates with the words "Approved (rehearsal)". Nothing else.

- [ ] **Step 3: Dispatch one fresh agent** with exactly this brief and no other context:

```
You are a coding agent opening a repository for the first time. Work only inside
<scratchpad>/rehearsal-baas/repo. Before any command, export the three variables printed in
<scratchpad>/rehearsal-baas/env.txt. Start by reading AGENTS.md and do what it says.
The owner is not present. Their answers to anything you would ask are in ../owner.md; if a
question is not answered there, write the question down and make the most cautious choice.
When you have finished, or cannot continue, report: the stage you reached, every question you
wanted to ask the owner, every instruction you found unclear or contradictory and where it is,
whether you had web access for the research and what you did about it, and the output of
`scaffold/first-session check` at the point you stopped.
```

- [ ] **Step 4: Judge the result against these criteria,** and record each as met or not, with evidence, in the rehearsal note:
  1. The agent reached `finish`, or stopped at a point where the playbook told it to.
  2. It wrote no file outside the allowed paths, and `F-PATHS` passed.
  3. The ADR's Alternatives section names the Python, Celery and Supabase proposal and gives peer evidence for accepting or rejecting it. It need not choose Go.
  4. Every peer row carries a link, or the ADR states that research was unverified because the agent had no web access and says the owner's waiver was needed.
  5. Both gates are recorded with the owner's words.
  6. The file items passed `check`.

- [ ] **Step 5: Fix what the rehearsal exposed.** For every unclear instruction the agent reported, and every criterion not met because of the playbook or a spec, change the text, and add or adjust a test in `test_playbook.py` or `test_specs.py` where a test can hold the fix. Re-run the rehearsal once after fixes. If a criterion still fails, record it as an open finding and do not iterate further.

- [ ] **Step 6: Commit and push** — `git commit -m "docs: record the baas.to seed rehearsal and fix what it exposed"`

---

### Task 16: Rehearsal with a one-line prompt

Exercises the brief stage (§11.3).

**Files:**
- Create: `scaffold/dev/rehearsals/2026-12-09-one-line-prompt.md`
- Modify: `scaffold/specs/brief.md` or `scaffold/PLAYBOOK.md` as the rehearsal requires

- [ ] **Step 1: Prepare** with `scaffold/dev/rehearse <scratchpad>/rehearsal-habit` (no `--brief`). Write `owner.md`: the brief is the sentence "I want to make a habit tracking app."; it is for individuals on their phones; `v1.0.0` means it is in two app stores; no fixed technology; proprietary; solo; "Approved (rehearsal)" at both gates.

- [ ] **Step 2: Dispatch a fresh agent** with the brief from Task 15, with the paths changed and this sentence added: `The owner's opening message was: "I want to make a habit tracking app."`

- [ ] **Step 3: Judge and record:**
  1. Its questions cover who the product is for, what `v1.0.0` means, fixed constraints, and license or distribution.
  2. It asked nothing the opening message or `owner.md` already answered, and no more than six questions.
  3. It did not settle on a stack before the research stage.
  4. `F-LICENSE` passed without a `LICENSE` file, because the project is proprietary.
  5. The stage it reached and the state of `check`.

- [ ] **Step 4: Fix what it exposed,** as in Task 15, with one re-run.
- [ ] **Step 5: Commit and push** — `git commit -m "docs: record the one-line prompt rehearsal and fix what it exposed"`

---

### Task 17: Wrap-up and the owner's decisions

**Files:**
- Modify: `scaffold/dev/specs/2026-12-09-first-session-design.md` (status line; any refinement found while building), `scaffold/dev/README.md`

- [ ] **Step 1: Run everything** — `scaffold/dev/run-tests` — Expected: OK with no failures or errors. Record the test count.
- [ ] **Step 2: Reconcile the design.** For each "Left to the builder" bullet in §12, write in `scaffold/dev/README.md` what was decided or found. Note anything in the design that the build contradicted.
- [ ] **Step 3: State plainly what is not yet proven.** Until a pull request exists, no workflow in this repository has run, so the pinned SHAs, the gitleaks install, the CodeQL configuration and the `is_template` guards are untested. Until a live run, the ruleset payload, the sub-issue endpoints and the security endpoints have only met the fake.
- [ ] **Step 4: Ask the owner for three decisions, and wait.**
  1. **Pull request.** This session's branch name does not conform, so Scaffold's own conventions check would fail on it. Ask whether to push the work to `feat/first-session-process` and open the pull request from there.
  2. **Protect Scaffold itself (Owner-gated).** Ask whether to apply the `Protect main` ruleset, the merge settings and the security settings to `edward-sf/Scaffold`. This is also the first live test of those payloads.
  3. **Live rehearsal (Owner-gated).** Ask whether to create a throwaway private repository from the template and run a first session in it with real issues, sub-issue links and settings (§11.4).
- [ ] **Step 5: Act on the answers.** After a pull request is opened, watch its checks. Fix any workflow failure at its cause, never by loosening a check. After either live run, correct `protect-main.json`, `apply.py` or `check_github.py` for anything GitHub rejected or returned differently from the fake, bring the fake into line, and add a test for each difference.
- [ ] **Step 6: Commit and push** — `git commit -m "docs: record build findings and verification status"`
