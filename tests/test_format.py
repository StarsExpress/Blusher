"""The format check: trailing whitespace, tabs, carriage returns, blank runs and the last newline."""

from __future__ import annotations

from blusher.checks import format as format_check
from blusher.sources import Source


def messages(text: str) -> list[str]:
    """The messages the format check reports for one source's text."""
    findings = format_check.run([Source("module.py", text)])

    return [finding.message for finding in findings]


def test_a_clean_file_reports_nothing() -> None:
    assert messages('"""A module."""\n') == []


def test_an_empty_file_reports_nothing() -> None:
    assert messages("") == []


def test_trailing_whitespace_is_reported() -> None:
    assert messages("value = 1  \n") == ["remove the trailing whitespace"]


def test_tab_indentation_is_reported() -> None:
    assert messages("\tpass\n") == ["indent with spaces, not tabs"]


def test_carriage_returns_are_reported() -> None:
    assert messages("value = 1\r\n") == ["use LF line endings, not CRLF"]


def test_more_than_two_blank_lines_are_reported() -> None:
    assert messages("value = 1\n\n\n\nvalue = 2\n") == [
        "keep at most 2 blank lines in a row"
    ]


def test_a_file_without_a_final_newline_is_reported() -> None:
    assert messages("value = 1") == ["end the file with a newline"]


def test_a_file_with_two_final_newlines_is_reported() -> None:
    assert messages("value = 1\n\n") == ["end the file with exactly one newline"]


def test_a_finding_names_its_rule() -> None:
    findings = format_check.run([Source("module.py", "value = 1  \n")])

    assert findings[0].rule == "trailing-whitespace"
    assert "[format:trailing-whitespace]" in findings[0].render()


def test_an_unreadable_source_is_a_finding() -> None:
    findings = format_check.run([Source("missing.py", None, "No such file")])

    assert len(findings) == 1
    assert findings[0].rule == "unreadable"
    assert "cannot read the file" in findings[0].message


def test_an_ignored_rule_is_dropped() -> None:
    source = Source("module.py", "value = 1  \n", ignored=frozenset({"trailing-whitespace"}))

    assert format_check.run([source]) == []


def test_an_ignored_unreadable_source_is_dropped() -> None:
    source = Source("missing.py", None, "No such file", ignored=frozenset({"unreadable"}))

    assert format_check.run([source]) == []
