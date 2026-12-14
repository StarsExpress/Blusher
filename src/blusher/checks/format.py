"""The `format` check: whitespace no human would leave behind, on files that do not need a tree.

These are the differences a formatter removes: trailing spaces, tabs used as indentation, carriage
returns, more than two blank lines in a row, and a file that does not end in exactly one newline. A
file that cannot be read is a finding, not a silent skip.
"""

from __future__ import annotations

from pathlib import Path

from blusher.findings import Finding
from blusher.sources import as_display_path, read_text

MAXIMUM_BLANK_LINES = 2


def run(
    root: Path, files: list[Path], config: object | None = None
) -> list[Finding]:
    """Every whitespace finding in the given files."""
    findings: list[Finding] = []

    for path in files:
        display_path = as_display_path(root, path)

        try:
            text = read_text(path)

        except OSError as error:
            findings.append(
                Finding("format", display_path, 1, 1, f"cannot read the file: {error}")
            )
            continue

        findings.extend(check_text(display_path, text))

    return findings


def check_text(display_path: str, text: str) -> list[Finding]:
    """Every whitespace finding in one file's text."""
    findings: list[Finding] = []
    lines = text.split("\n")
    findings.extend(line_findings(display_path, lines))
    findings.extend(file_end_findings(display_path, text, lines))

    return findings


def line_findings(display_path: str, lines: list[str]) -> list[Finding]:
    """Trailing whitespace, tab indentation, carriage returns and blank-line runs, line by line."""
    findings: list[Finding] = []
    blank_run = 0
    blank_run_start = 0

    for number, line in enumerate(lines, start=1):
        if line.rstrip(" \t") != line:
            findings.append(
                Finding(
                    "format",
                    display_path,
                    number,
                    len(line.rstrip(" \t")) + 1,
                    "remove the trailing whitespace",
                )
            )

        indentation = line[: len(line) - len(line.lstrip())]

        if "\t" in indentation:
            findings.append(
                Finding(
                    "format",
                    display_path,
                    number,
                    indentation.index("\t") + 1,
                    "indent with spaces, not tabs",
                )
            )

        if line.endswith("\r"):
            findings.append(
                Finding(
                    "format",
                    display_path,
                    number,
                    len(line),
                    "use LF line endings, not CRLF",
                )
            )

        if line.strip():
            blank_run = 0
            continue

        if blank_run == 0:
            blank_run_start = number

        blank_run += 1

        if blank_run == MAXIMUM_BLANK_LINES + 1:
            findings.append(
                Finding(
                    "format",
                    display_path,
                    blank_run_start,
                    1,
                    f"keep at most {MAXIMUM_BLANK_LINES} blank lines in a row",
                )
            )

    return findings


def file_end_findings(
    display_path: str, text: str, lines: list[str]
) -> list[Finding]:
    """The file ends in exactly one newline, and an empty file says nothing."""
    if not text:
        return []

    last_number = max(len(lines), 1)

    if not text.endswith("\n"):
        column = len(lines[-1]) + 1 if lines else 1

        return [
            Finding("format", display_path, last_number, column, "end the file with a newline")
        ]

    if text.endswith("\n\n"):
        return [
            Finding(
                "format",
                display_path,
                last_number,
                1,
                "end the file with exactly one newline",
            )
        ]

    return []
