"""The few git commands the tool runs, in the repository at `root`."""

import os
import re
import subprocess
from pathlib import Path

# A push of HEAD to this branch, with --dry-run, tells whether the remote would accept a push; nothing is created.
ACCESS_CHECK = "HEAD:refs/heads/first-session-access-check"
PUSH_CHECK_TIMEOUT = 60  # seconds
PUSH_CHECK_TIMED_OUT = "the push check timed out"    # how can_push's message begins when the check took too long

_GITHUB_REMOTE = re.compile(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                            r"([^/\s]+)/([^/\s]+?)(?:\.git)?")


def parse_remote(url: str) -> tuple[str, str] | None:
    """(owner, repo) of a GitHub remote URL in the https, scp-like or ssh form; None for anything else."""
    match = _GITHUB_REMOTE.fullmatch(url.strip())
    return (match.group(1), match.group(2)) if match else None


class Git:
    def __init__(self, root: Path):
        self.root = Path(root)

    def run(self, *args: str) -> subprocess.CompletedProcess:
        """Run `git <args>` in the repository and capture its output as text; a non-zero exit does not raise."""
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True)

    def ls_files(self) -> list[str]:
        """The tracked paths, relative to the root. Raises RuntimeError if git cannot list them."""
        result = self.run("ls-files", "-z")
        if result.returncode != 0:
            raise RuntimeError(f"git ls-files failed: {result.stderr.strip()}")
        return [path for path in result.stdout.split("\0") if path]

    def is_clean(self) -> bool:
        """True if `git status --porcelain` succeeds and lists nothing: no change, staged or not, no untracked file."""
        result = self.run("status", "--porcelain")
        return result.returncode == 0 and not result.stdout

    def origin(self) -> tuple[str, str] | None:
        """(owner, repo) from the URL of the `origin` remote, or None if there is none or it is not on GitHub."""
        result = self.run("remote", "get-url", "origin")
        return parse_remote(result.stdout) if result.returncode == 0 else None

    def can_push(self) -> tuple[bool, str]:
        """Whether `origin` would accept a push from this credential, and git's message, by a dry-run push.

        Nothing can prompt, so a missing credential fails at once: no stdin, no controlling terminal (a new session,
        on POSIX), GIT_TERMINAL_PROMPT=0 and SSH_ASKPASS_REQUIRE=never. The user's own ssh setup is used as it is.
        A check that takes longer than PUSH_CHECK_TIMEOUT seconds counts as a failure.
        """
        try:
            result = subprocess.run(["git", "push", "--dry-run", "origin", ACCESS_CHECK], cwd=self.root,
                                    capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                    env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "SSH_ASKPASS_REQUIRE": "never"},
                                    start_new_session=os.name == "posix", timeout=PUSH_CHECK_TIMEOUT)
        except subprocess.TimeoutExpired:
            return False, f"{PUSH_CHECK_TIMED_OUT} after {PUSH_CHECK_TIMEOUT} seconds"
        return result.returncode == 0, (result.stderr or result.stdout).strip()
