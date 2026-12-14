import hashlib
import os
import re
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WF = ROOT / ".github/workflows"


def heredocs(text):                      # python bodies of `python3 - <<'PY'` blocks
    return [textwrap.dedent(b) for b in re.findall(r"python3 - <<'PY'\n(.*?)\n\s*PY\n", text, re.S)]


def verdict(script, **env):              # True if the script exits 0
    return subprocess.run([sys.executable, "-c", script], env={**os.environ, **env},
                          capture_output=True).returncode == 0


def job_ifs(text, job):                  # values of the `if:` lines set on `jobs.<job>` itself
    lines = text.splitlines()
    key = lines.index(f"  {job}:", lines.index("jobs:"))
    ifs = []
    for line in lines[key + 1:]:
        if line.strip() and not line.startswith("    "):
            break                        # the next job or top-level key ends this job's block
        if line.startswith("    if: "):
            ifs.append(line[len("    if: "):])
    return ifs


def block_keys(text, key):               # keys set directly under the top-level `key:` block
    lines = text.splitlines()
    keys = []
    for line in lines[lines.index(f"{key}:") + 1:]:
        if line.strip() and not line.startswith(" "):
            break                        # the next top-level key ends the block
        found = re.match(r"  ([\w-]+):", line)
        if found:
            keys.append(found.group(1))
    return keys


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
        self.assertEqual(job_ifs(text, "readiness"), [
            "${{ github.event_name == 'pull_request' && !github.event.pull_request.base.repo.is_template"
            " && github.actor != 'dependabot[bot]' }}"])
        self.assertEqual(job_ifs(text, "tool-tests"), [
            "${{ github.event_name == 'pull_request' && github.event.pull_request.base.repo.is_template }}"])

    def test_first_session_runs_on_pull_requests_only(self):
        self.assertEqual(block_keys((WF / "first-session.yml").read_text(), "on"), ["pull_request"])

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


if __name__ == "__main__":
    unittest.main()
