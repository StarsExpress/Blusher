"""The `format` check: whitespace no human would leave behind, on text a formatter would rewrite.

These are the differences a formatter removes: trailing spaces, tabs used as indentation, carriage
returns, more than two blank lines in a row, and a file that does not end in exactly one newline. A
source whose text could not be read is a finding, not a silent skip.
"""

from __future__ import annotations

from blusher.findings import Finding
from blusher.sources import Source

MAXIMUM_BLANK_LINES = 2


def run(
    sources: list[Source], config: object | None = None
) -> list[Finding]:
    """Every whitespace finding in the given sources."""
    findings: list[Finding] = []

    for source in sources:
        if source.text is None:
            finding = Finding(
                "format",
                "unreadable",
                source.display,
                1,
                1,
                f"cannot read the file: {source.error}",
            )

            if finding.rule not in source.ignored:
                findings.append(finding)

            continue

        findings.extend(
            finding
            for finding in check_text(source.display, source.text)
            if finding.rule not in source.ignored
        )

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
                    "trailing-whitespace",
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
                    "tab-indentation",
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
                    "crlf-line-ending",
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
                    "blank-line-run",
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
            Finding(
                "format",
                "final-newline",
                display_path,
                last_number,
                column,
                "end the file with a newline",
            )
        ]

    if text.endswith("\n\n"):
        return [
            Finding(
                "format",
                "final-newline",
                display_path,
                last_number,
                1,
                "end the file with exactly one newline",
            )
        ]

    return []
