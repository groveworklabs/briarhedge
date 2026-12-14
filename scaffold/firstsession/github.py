"""The tool's only door to GitHub: `gh api` calls under repos/{owner}/{repo}."""

import json
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlencode

Runner = Callable[[list[str], str | None], tuple[int, str, str]]

PER_PAGE = 100


class GhMissing(Exception):
    """gh is not installed."""


class GhError(Exception):
    """gh ran but returned no usable HTTP response (network, auth, a body that is not JSON)."""


@dataclass(frozen=True)
class Response:
    status: int
    data: Any

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    @property
    def refused(self) -> bool:
        return self.status in (401, 403)

    @property
    def message(self) -> str:
        if isinstance(self.data, dict) and "message" in self.data:
            return self.data["message"]
        return ""


def run_gh(argv: list[str], stdin: str | None) -> tuple[int, str, str]:
    done = subprocess.run(argv, input=stdin, capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout, done.stderr


_STATUS_LINE = re.compile(r"HTTP/\S+ (\d{3})")
_BLANK_LINE = re.compile(r"\r?\n\r?\n")


class GitHub:
    def __init__(self, owner: str, repo: str, runner: Runner = run_gh):
        self.owner = owner
        self.repo = repo
        self.runner = runner

    def request(self, method: str, path: str, body: dict | None = None) -> Response:
        target = f"repos/{self.owner}/{self.repo}" + (f"/{path}" if path else "")
        argv = ["gh", "api", "--include", "--method", method, target]
        stdin = None
        if body is not None:
            argv += ["--input", "-"]
            stdin = json.dumps(body)
        try:
            code, out, err = self.runner(argv, stdin)
        except FileNotFoundError as e:
            raise GhMissing("gh is not installed") from e
        first_line = out.split("\n", 1)[0]
        match = _STATUS_LINE.match(first_line)
        if not match:
            raise GhError(err.strip() or out.strip() or f"gh exited {code} without an HTTP response")
        status = int(match.group(1))
        parts = _BLANK_LINE.split(out, 1)
        text = parts[1].strip() if len(parts) > 1 else ""
        try:
            return Response(status, json.loads(text) if text else None)
        except json.JSONDecodeError as e:
            raise GhError(f"HTTP {status}: the response body is not JSON") from e

    def get_all(self, path: str, params: dict[str, str] | None = None) -> Response:
        items: list = []
        page = 1
        while True:
            query = urlencode({**(params or {}), "per_page": str(PER_PAGE), "page": str(page)})
            r = self.request("GET", f"{path}?{query}")
            if not r.ok or not isinstance(r.data, list):
                return r
            items.extend(r.data)
            if len(r.data) < PER_PAGE:
                return Response(r.status, items)
            page += 1
