"""Where the tool finds the repository, its own files and the session state."""

from pathlib import Path


class Paths:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.scaffold = self.root / "scaffold"
        self.session = self.scaffold / "session"
        self.templates = self.scaffold / "templates"
        self.specs = self.scaffold / "specs"
        self.dev = self.scaffold / "dev"
        self.manifest = self.session / "manifest.toml"
        self.repo = self.session / "repo.json"
        self.lock = self.session / "lock.json"
        self.approvals = self.session / "approvals.json"
        self.unavailable = self.session / "unavailable.json"
        self.ruleset_out = self.session / "protect-main.json"
        self.shipped = self.templates / "shipped.sha256"
        self.workflow = self.root / ".github/workflows/first-session.yml"

    @classmethod
    def discover(cls) -> "Paths":
        return cls(Path(__file__).resolve().parents[2])
