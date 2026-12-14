"""Shared test helpers: a fresh instance of the template, a client on the fake, the fixture manifest and docs,
and the AppliedInstance mixin."""

import contextlib
import io
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from dev.fake_github import FakeGitHub
from firstsession.apply import reconcile
from firstsession.cli import main
from firstsession.git import Git
from firstsession.github import GitHub
from firstsession.manifest import Manifest, load
from firstsession.markers import BANNER_BEGIN, BANNER_END
from firstsession.paths import Paths
from firstsession.render import INSTALL_ONCE, render_all
from firstsession.state import IssueRef, Lock, RepoIdentity, load_lock, save_repo

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TEMPLATE_ROOT = Path(__file__).resolve().parents[3]
SKIPPED = ("scaffold/dev/", "scaffold/session/")
# The agent-guide fixtures have lowercase names so that no agent harness loads them as instructions.
DOCS ={"README.md": "README.md", "LICENSE": "LICENSE", "PRODUCT.md": "docs/PRODUCT.md",   # fixture -> destination
        "adr.md": "docs/adr/0001-stack.md", "agents.md": "AGENTS.md", "claude.md": "CLAUDE.md",
        "copilot-instructions.md": ".github/copilot-instructions.md"}
_WRITE_LINE = re.compile(r"(?m)^.*<!--\s*scaffold:write\b.*$")

LOCK = Lock(1, {"v0.1.0": IssueRef(1, 1001), "scaffold": IssueRef(2, 1002), "reserve": IssueRef(3, 1003),
                "v1.0.0": IssueRef(4, 1004), "release": IssueRef(5, 1005)})
REPO = RepoIdentity("octo", "demo", False, "main")


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def make_instance(tmp: Path) -> Paths:
    """Copy the template's files, except scaffold/dev and scaffold/session, into tmp as a new repository."""
    tmp = Path(tmp)
    listed = _git(TEMPLATE_ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    for name in sorted(set(filter(None, listed.split("\0")))):
        src = TEMPLATE_ROOT / name
        if name.startswith(SKIPPED) or not src.is_file():
            continue
        dst = tmp / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    _git(tmp, "init", "-q", "-b", "main")
    _git(tmp, "config", "user.name", "Scaffold Tests")
    _git(tmp, "config", "user.email", "tests@example.invalid")
    _git(tmp, "config", "commit.gpgsign", "false")
    _git(tmp, "add", "-A")
    _git(tmp, "commit", "-q", "-m", "Initial commit")
    p = Paths(tmp)
    save_repo(p, RepoIdentity("octo", "demo", False, "main"))
    return p


def client(fake: FakeGitHub) -> GitHub:
    return GitHub(fake.owner, fake.repo, fake.runner)


def fixture_manifest() -> Manifest:
    return load(FIXTURES / "manifest.toml")


def write_valid_docs(p: Paths) -> None:
    """Complete the documents of the instance at p: copy fixtures/docs into place, keeping the banner at the top
    of AGENTS.md, and replace every scaffold:write line of the installed templates with "Written for the test."."""
    agents = (p.root / "AGENTS.md").read_text(encoding="utf-8")
    banner = agents[agents.index(BANNER_BEGIN):agents.index(BANNER_END) + len(BANNER_END)]
    for name, dest in DOCS.items():
        text = (FIXTURES / "docs" / name).read_text(encoding="utf-8")
        if dest == "AGENTS.md":
            text = f"{banner}\n\n{text}"
        target = p.root / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    for dest in INSTALL_ONCE:
        target = p.root / dest
        text = _WRITE_LINE.sub("Written for the test.", target.read_text(encoding="utf-8"))
        target.write_text(text, encoding="utf-8")


class AppliedInstance:
    """A mixin for unittest.TestCase: an instance with Gate 2 recorded, the fixture manifest applied to
    `self.fake`, its files rendered and written, docs pull request #6 open on the fake, and everything staged.

    Sets self.p, self.m, self.repo, self.fake and self.lock.
    """

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.p = make_instance(Path(self.tmp.name))
        self.m = fixture_manifest(); self.repo = REPO; self.fake = FakeGitHub()
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest)
        (self.p.root / "docs/adr").mkdir(parents=True); (self.p.root / "docs/adr/0001-stack.md").write_text("x")
        with contextlib.redirect_stdout(io.StringIO()):
            main(["record", "gate", "2", "--text", "Approved."], paths=self.p)
        reconcile(client(self.fake), self.m, self.repo, self.p, dry_run=False)
        self.lock = load_lock(self.p); render_all(self.m, self.repo, self.lock, self.p); write_valid_docs(self.p)
        self.fake.add_pull(6, "docs: establish product spec and roadmap", "docs/first-session")
        Git(self.p.root).run("add", "-A")
