"""The `blusher` command.

    blusher check [PATH] [--format] [--style] [--names]
    blusher hook

`check` reads the target's nearest `[tool.blusher]` table and runs the selected checks over the Python
files under the target. Exit code 0 = clean, 1 = findings, 2 = the checks could not run (no such path,
a bad `[tool.blusher]` table). Code 2 means "did not run", never "clean".

`hook` is what the Stop hooks call, both Claude Code's and the DSH bundle's: it reads the event on
stdin, runs the configured checks in the session's folder, and prints its decision as JSON. It always
exits 0, because a hook that exits non-zero reports itself as broken, not as a finding.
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
from blusher.sources import python_files


def build_parser() -> argparse.ArgumentParser:
    """The argument parser for the one command a hook calls and the one a person calls."""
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
        "path", nargs="?", default=".", type=Path, help="what to check (default: .)"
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

    commands.add_parser("hook", help="the Stop hook: print a decision as JSON")

    return parser


def selected_checks(options: argparse.Namespace) -> tuple[str, ...]:
    """The checks named on the command line, or the empty tuple for "whatever the config says"."""
    return tuple(
        name for name in CHECK_NAMES if getattr(options, name, False)
    )


def target_root(target: Path) -> Path:
    """The folder a target names: itself when it is a folder, its parent when it is a file."""
    resolved = target.resolve()

    return resolved if resolved.is_dir() else resolved.parent


def run_checks(
    root: Path, config: Config, selected: tuple[str, ...]
) -> tuple[list[Finding], int]:
    """Run the selected checks over the root; returns the findings and how many files were read."""
    files = python_files(root, config.exclude)
    findings: list[Finding] = []

    for name in selected:
        findings.extend(CHECKS[name](root, files, config))

    return sorted_findings(findings), len(files)


def command_check(target: Path, selected: tuple[str, ...]) -> int:
    """Run the checks and print either the findings or a clean line; returns the exit code."""
    if not target.exists():
        print(f"blusher: no such path: {target}", file=sys.stderr)

        return 2

    root = target_root(target)

    try:
        config = load_config(root)

    except ConfigError as error:
        print(f"blusher: {error}", file=sys.stderr)

        return 2

    names = selected or config.checks
    findings, file_count = run_checks(root, config, names)

    if findings:
        for finding in findings:
            print(finding.render())

        print(f"blusher: {len(findings)} finding(s) in {file_count} file(s) checked")

        return 1

    print(f"blusher: clean, {file_count} file(s) checked")

    return 0


def command_hook() -> int:
    """Run the Stop hook and print its decision, if it has one; always returns 0."""
    payload = run_hook()

    if payload is not None:
        print(json.dumps(payload))

    return 0


def main(arguments: list[str] | None = None) -> int:
    """The command entry point."""
    options = build_parser().parse_args(arguments)

    if options.command == "check":
        return command_check(options.path, selected_checks(options))

    return command_hook()
