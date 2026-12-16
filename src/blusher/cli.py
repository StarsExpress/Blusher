"""The `blusher` command.

    blusher check [TARGET] [--format] [--style] [--names]
    blusher check --content --path PATH < file.py
    blusher hook

`check` reads the nearest `[tool.blusher]` table and runs the selected checks over the target. A file
target is checked as that one file, named on purpose, so `exclude` does not skip it; a folder target is
walked and `exclude` applies. `--content` checks text on stdin as the file `--path` names, for a write
that has not landed yet.

Exit codes: 0 = clean, 1 = findings, 2 = the checks could not run (no such path, no Python files, a bad
table, unusable stdin). Code 2 means "did not run", never "clean".

`hook` is what both hosts call. `hook --mark` records a written file and, when the project opted into
per-write feedback, exits 2 with the findings on stderr so the host hands them back to the model in the
same turn. A plain `hook` is the Stop decision as JSON and always exits 0, because a Stop hook that
exits non-zero reports itself as broken, not as a finding.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from blusher import __version__
from blusher.checks import CHECKS
from blusher.config import Config, ConfigError, load_config
from blusher.findings import Finding, sorted_findings
from blusher.hook import run_hook
from blusher.settings import CHECK_NAMES
from blusher.sources import Source, ignored_rules, load_sources, python_files


def build_parser() -> argparse.ArgumentParser:
    """The argument parser for the commands a hook and a person call."""
    parser = argparse.ArgumentParser(
        prog="blusher",
        description="Check a repository's formatting, style and naming.",
    )
    parser.add_argument(
        "--version", action="version", version=f"blusher {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser(
        "check", help="run the checks over a file or a folder"
    )
    check.add_argument(
        "target",
        nargs="?",
        default=None,
        type=Path,
        help="what to check (default: .)",
    )
    check.add_argument(
        "--format", action="store_true", help="check whitespace and line endings"
    )
    check.add_argument(
        "--style", action="store_true", help="check the rules a formatter cannot see"
    )
    check.add_argument(
        "--names", action="store_true", help="check how names are spelled"
    )

    check.add_argument(
        "--content",
        action="store_true",
        help="check UTF-8 on stdin as the file --path names",
    )
    check.add_argument(
        "--path",
        dest="content_path",
        type=Path,
        default=None,
        help="the path --content is checked as",
    )

    hook = commands.add_parser("hook", help="the Stop hook: print a decision as JSON")
    hook.add_argument(
        "--mark",
        action="store_true",
        help="record the file this write event touched, then exit",
    )

    return parser


def selected_checks(options: argparse.Namespace) -> tuple[str, ...]:
    """The checks named on the command line, or the empty tuple for "whatever the config says"."""
    return tuple(
        name for name in CHECK_NAMES if getattr(options, name, False)
    )


def run_checks(
    sources: list[Source], config: Config, selected: tuple[str, ...]
) -> list[Finding]:
    """Run the selected checks over the sources and return the findings in report order."""
    names = selected or config.checks
    findings: list[Finding] = []

    for name in names:
        findings.extend(CHECKS[name](sources, config))

    return sorted_findings(findings)


def report(sources: list[Source], config: Config, selected: tuple[str, ...]) -> int:
    """Print the findings, or the clean line, and return the exit code."""
    findings = run_checks(sources, config, selected)

    if findings:
        for finding in findings:
            print(finding.render())

        print(f"blusher: {len(findings)} finding(s) in {len(sources)} file(s) checked")

        return 1

    print(f"blusher: clean, {len(sources)} file(s) checked")

    return 0


def command_check(options: argparse.Namespace) -> int:
    """The `check` command: a target, or content on stdin, never both."""
    selected = selected_checks(options)

    if options.content:
        return command_content(options, selected)

    if options.content_path is not None:
        print("blusher: --path is only used with --content", file=sys.stderr)

        return 2

    return command_target(options.target or Path("."), selected)


def command_target(target: Path, selected: tuple[str, ...]) -> int:
    """Check one named file, or walk a folder."""
    if not target.exists():
        print(f"blusher: no such path: {target}", file=sys.stderr)

        return 2

    if target.is_file():
        return check_file_target(target, selected)

    return check_folder_target(target, selected)


def check_file_target(target: Path, selected: tuple[str, ...]) -> int:
    """Check exactly the file the caller named, even when `exclude` would skip it in a walk."""
    if target.suffix != ".py":
        print(f"blusher: not a Python file: {target}", file=sys.stderr)

        return 2

    try:
        config = load_config(target.parent)

    except ConfigError as error:
        print(f"blusher: {error}", file=sys.stderr)

        return 2

    resolved = target.resolve()
    sources = load_sources(
        target.parent, [resolved], config, {resolved: target.as_posix()}
    )

    return report(sources, config, selected)


def check_folder_target(root: Path, selected: tuple[str, ...]) -> int:
    """Walk the folder, honoring `exclude`, and refuse a folder with nothing to check."""
    try:
        config = load_config(root)

    except ConfigError as error:
        print(f"blusher: {error}", file=sys.stderr)

        return 2

    files = python_files(root, config.exclude)

    if not files:
        print(f"blusher: no Python files under {root}", file=sys.stderr)

        return 2

    return report(load_sources(root, files, config), config, selected)


def command_content(options: argparse.Namespace, selected: tuple[str, ...]) -> int:
    """Check UTF-8 on stdin as the file `--path` names, without reading or writing that file."""
    if options.target is not None:
        print("blusher: --content takes no positional target", file=sys.stderr)

        return 2

    path = options.content_path

    if path is None:
        print("blusher: --content needs --path", file=sys.stderr)

        return 2

    if path.suffix != ".py":
        print(f"blusher: --path must name a Python file: {path}", file=sys.stderr)

        return 2

    try:
        text = sys.stdin.buffer.read().decode("utf-8")

    except (OSError, UnicodeDecodeError) as error:
        print(f"blusher: cannot read stdin: {error}", file=sys.stderr)

        return 2

    try:
        config = load_config(path.parent)

    except ConfigError as error:
        print(f"blusher: {error}", file=sys.stderr)

        return 2

    source = Source(path.as_posix(), text, "", ignored_rules(config, path))

    return report([source], config, selected)


def command_hook(mark: bool) -> int:
    """Run the hook: the Stop decision is JSON on stdout, write feedback is stderr and exit 2."""
    payload = run_hook(mark=mark)

    if payload is None:
        return 0

    if "feedback" in payload:
        print(payload["feedback"], file=sys.stderr)

        return 2

    print(json.dumps(payload))

    return 0


def main(arguments: list[str] | None = None) -> int:
    """The command entry point."""
    options = build_parser().parse_args(arguments)

    if options.command == "check":
        return command_check(options)

    return command_hook(options.mark)
