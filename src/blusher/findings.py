"""One finding, and the order findings are reported in."""

from __future__ import annotations

from dataclasses import dataclass

REPORT_SEPARATOR = " | "


@dataclass(frozen=True)
class Finding:
    """One place where a check found something, named by the rule it broke."""

    check: str
    rule: str
    path: str
    line: int
    column: int
    message: str

    def render(self) -> str:
        """The one-line form a terminal, an editor and a hook all read."""
        return f"{self.path}:{self.line}:{self.column}: [{self.check}:{self.rule}] {self.message}"

    def key(self) -> str:
        """What the hook remembers: the finding without its column, so a later edit does not loosen it."""
        return REPORT_SEPARATOR.join(
            (self.check, self.rule, self.path, str(self.line), self.message)
        )


def sorted_findings(findings: list[Finding]) -> list[Finding]:
    """Findings in a stable order, so two runs over the same tree report the same list."""
    return sorted(
        findings,
        key=lambda finding: (
            finding.path,
            finding.line,
            finding.column,
            finding.check,
            finding.rule,
            finding.message,
        ),
    )
