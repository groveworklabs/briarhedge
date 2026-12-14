"""The command line of scaffold/first-session.

Exit codes: 0 success; 1 a check fails, `finish` refuses, or `apply` hits an error; 2 a usage or
precondition error. Each subcommand has an `args_<name>` function that defines its arguments and a
`cmd_<name>(args, paths, runner) -> int` handler, registered in COMMANDS.
"""

import argparse
import os
import sys
from datetime import datetime, timezone

from firstsession import lifecycle
from firstsession.apply import SETTINGS_ITEMS
from firstsession.deliverables import CONFIRMABLE
from firstsession.github import Runner, run_gh
from firstsession.paths import Paths
from firstsession.state import (Approval, NotInitialised, load_approvals, load_lock, load_repo, load_unavailable,
                                save_approvals, save_lock, save_unavailable)


def usage_error(message: str) -> int:
    print(f"first-session: {message}", file=sys.stderr)
    return 2


# -- init ----------------------------------------------------------------------

def args_init(p: argparse.ArgumentParser) -> None:
    pass


def cmd_init(args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    return lifecycle.init(paths, runner, os.environ)


# -- plan ----------------------------------------------------------------------

def _repo_and_manifest(paths: Paths) -> tuple | int:
    """(repository identity, manifest), or exit code 2 after printing why they cannot be had."""
    from firstsession.manifest import ManifestError, load
    try:
        repo = load_repo(paths)
    except NotInitialised as e:
        return usage_error(str(e))
    where = paths.manifest.relative_to(paths.root)
    if not paths.manifest.is_file():
        return usage_error(f"no roadmap manifest yet; write {where}")
    try:
        return repo, load(paths.manifest)
    except ManifestError as e:
        usage_error(f"{where} has {len(e.problems)} problem(s):")
        for problem in e.problems:
            print(f"  {problem}", file=sys.stderr)
        return 2


def _reconcile(paths: Paths, runner: Runner, repo, m, *, dry_run: bool):
    """The outcome of `apply.reconcile`, or None after printing the error that stopped it."""
    from firstsession.apply import ApplyError, reconcile
    from firstsession.github import GhError, GhMissing, GitHub
    try:
        return reconcile(GitHub(repo.owner, repo.name, runner), m, repo, paths, dry_run=dry_run)
    except (ApplyError, GhError, GhMissing) as e:
        print(f"first-session: {e}", file=sys.stderr)
        return None


def args_plan(p: argparse.ArgumentParser) -> None:
    pass


def _repository_line(repo) -> None:
    """The first line plan and apply print: where the changes go."""
    print(f"Repository: {repo.owner}/{repo.name}")


def cmd_plan(args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    loaded = _repo_and_manifest(paths)
    if isinstance(loaded, int):
        return loaded
    _repository_line(loaded[0])
    outcome = _reconcile(paths, runner, *loaded, dry_run=True)
    if outcome is None:
        return 1
    for action in outcome.actions:
        print(f"{action.kind}  {action.target}")
    print("Nothing is written to GitHub by plan.")
    return 0


# -- apply ---------------------------------------------------------------------

def args_apply(p: argparse.ArgumentParser) -> None:
    pass


def cmd_apply(args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    from firstsession.apply import find_adr
    loaded = _repo_and_manifest(paths)
    if isinstance(loaded, int):
        return loaded
    missing = []
    if "2" not in load_approvals(paths).gates:
        missing.append("a recorded Gate 2 approval; record the owner's words with: "
                       "scaffold/first-session record gate 2 --text \"<the owner's words>\"")
    if find_adr(paths) is None:
        missing.append("exactly one stack decision record at docs/adr/0001-<slug>.md")
    if missing:
        for what in missing:
            usage_error(f"apply needs {what}")
        return 2
    _repository_line(loaded[0])
    outcome = _reconcile(paths, runner, *loaded, dry_run=False)
    if outcome is None:
        return 1
    for action in outcome.actions:
        print(f"{action.kind}  {action.target}")
    if not outcome.actions:
        print("No changes made.")
    if outcome.refusals:
        print("\nNeeds the owner:")
        for r in outcome.refusals:
            print(f"- {r.item}: {r.what}\n    Run: {r.command}\n    Or in GitHub: {r.ui}")
    if outcome.unavailable:
        print("\nNot available on this repository:")
        for item, reason in outcome.unavailable.items():
            print(f"- {item}: {reason}")
    if outcome.orphans:
        print("\nIn the lock but not in the manifest:")
        for orphan in outcome.orphans:
            print(f"- {orphan}")
    return 0


# -- render --------------------------------------------------------------------

def args_render(p: argparse.ArgumentParser) -> None:
    pass


def cmd_render(args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    from firstsession.manifest import ManifestError, load
    from firstsession.render import INSTALL_ONCE, render_all
    try:
        repo = load_repo(paths)
    except NotInitialised as e:
        return usage_error(str(e))
    if not paths.manifest.is_file():
        return usage_error(f"no roadmap manifest at {paths.manifest.relative_to(paths.root)}")
    try:
        m = load(paths.manifest)
    except ManifestError as e:
        return usage_error("the manifest is invalid:\n" + "\n".join(f"  {p}" for p in e.problems))
    written = render_all(m, repo, load_lock(paths), paths)
    for dest in written:
        print(dest)
    for dest in INSTALL_ONCE:
        if dest not in written:
            print(f"kept  {dest}")
    return 0


# -- check ---------------------------------------------------------------------

def args_check(p: argparse.ArgumentParser) -> None:
    p.add_argument("--pr", type=_positive_int, metavar="N",
                   help="the docs pull request's number (default: the one recorded)")
    p.add_argument("--format", choices=["text", "markdown"], default="text", help="the report's format")


def cmd_check(args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    from firstsession import report
    from firstsession.check import exit_code, run
    from firstsession.github import GitHub
    try:
        repo = load_repo(paths)
    except NotInitialised as e:
        return usage_error(str(e))
    results = run(paths, GitHub(repo.owner, repo.name, runner), pr=args.pr)
    print(report.markdown(results, repo) if args.format == "markdown" else report.text(results, repo))
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as f:
            f.write(report.markdown(results, repo) + "\n")
    return exit_code(results)


# -- record --------------------------------------------------------------------

def _positive_int(value: str) -> int:
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError(f"not a pull request number: {value!r}")
    return int(value)


def args_record(p: argparse.ArgumentParser) -> None:
    kinds = p.add_subparsers(dest="kind", required=True, metavar="{gate,confirm,unavailable,pr}")
    gate = kinds.add_parser("gate", help="record the owner's approval of Gate 1 or Gate 2")
    gate.add_argument("gate", choices=["1", "2"])
    confirm = kinds.add_parser("confirm", help="record the owner's confirmation that one of the seven repository "
                                               "settings is on, when the check cannot read it")
    confirm.add_argument("id", metavar="ID", help=f"one of: {', '.join(CONFIRMABLE)}")
    for sub in (gate, confirm):
        sub.add_argument("--text", required=True, help="the owner's words, verbatim")
        sub.add_argument("--by", help="who approved (default: the repository owner)")
    unavailable = kinds.add_parser("unavailable", help="record GitHub's answer, as the owner quotes it, that a "
                                                       "feature is not available to this private repository")
    unavailable.add_argument("id", metavar="ID", help=f"one of: {', '.join(SETTINGS_ITEMS)}")
    unavailable.add_argument("--text", required=True, help="GitHub's message, verbatim")
    pr = kinds.add_parser("pr", help="record the number of the docs pull request")
    pr.add_argument("number", type=_positive_int, metavar="NUMBER")


def _record_unavailable(args: argparse.Namespace, paths: Paths, repo) -> int:
    if args.id not in SETTINGS_ITEMS:
        return usage_error(f"{args.id} cannot be recorded as not available; record unavailable takes one of: "
                           f"{', '.join(SETTINGS_ITEMS)}")
    if not repo.private:
        return usage_error(f"{repo.owner}/{repo.name} is public, as scaffold/session/repo.json records; GitHub offers "
                           "these features to public repositories, so record unavailable is only for a private one")
    unavailable = load_unavailable(paths)
    unavailable[args.id] = args.text
    save_unavailable(paths, unavailable)
    print(f"Recorded {args.id} as not available: \"{args.text}\"")
    return 0


def cmd_record(args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    try:
        repo = load_repo(paths)
    except NotInitialised as e:
        return usage_error(str(e))
    if args.kind == "pr":
        lock = load_lock(paths)
        lock.pr = args.number
        save_lock(paths, lock)
        print(f"Recorded docs pull request #{args.number}.")
        return 0
    if not args.text.strip():
        return usage_error("--text must not be empty")
    if args.kind == "unavailable":
        return _record_unavailable(args, paths, repo)
    if args.kind == "confirm" and args.id not in CONFIRMABLE:
        return usage_error(f"{args.id} cannot be confirmed; record confirm takes one of: {', '.join(CONFIRMABLE)}")
    by = args.by or repo.owner
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    approvals = load_approvals(paths)
    if args.kind == "gate":
        approvals.gates[args.gate] = Approval(args.text, by, at)
        what = f"Gate {args.gate} approval"
    else:
        approvals.confirmations[args.id] = Approval(args.text, by, at)
        what = f"owner confirmation of {args.id}"
    save_approvals(paths, approvals)
    print(f"Recorded {what} by {by}.")
    return 0


# -- finish --------------------------------------------------------------------

def args_finish(p: argparse.ArgumentParser) -> None:
    pass


def cmd_finish(args: argparse.Namespace, paths: Paths, runner: Runner) -> int:
    return lifecycle.finish(paths, runner)


# -- the table and the entry point ---------------------------------------------

COMMANDS = {
    "init": ("set up the session (Stage 0)", args_init, cmd_init),
    "plan": ("validate the manifest and print what apply would change", args_plan, cmd_plan),
    "apply": ("make the GitHub changes", args_apply, cmd_apply),
    "render": ("write the rendered files", args_render, cmd_render),
    "check": ("the readiness check", args_check, cmd_check),
    "record": ("store a gate approval, an owner confirmation, a feature GitHub does not offer, or the docs PR number",
               args_record, cmd_record),
    "finish": ("end the first session (Stage 8)", args_finish, cmd_finish),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="first-session")
    commands = parser.add_subparsers(dest="command", required=True, metavar="{" + ",".join(COMMANDS) + "}")
    for name, (help_text, add_args, handler) in COMMANDS.items():
        sub = commands.add_parser(name, help=help_text)
        add_args(sub)
        sub.set_defaults(handler=handler)
    return parser


def main(argv: list[str] | None = None, *, paths: Paths | None = None, runner: Runner = run_gh) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    return args.handler(args, paths or Paths.discover(), runner)
