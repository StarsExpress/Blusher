"""The format check: trailing whitespace, tabs, carriage returns, blank runs and the last newline."""

from __future__ import annotations

from blusher.checks import format as format_check


def messages(text: str) -> list[str]:
    """The messages the format check reports for one file's text."""
    return [
        finding.message for finding in format_check.check_text("module.py", text)
    ]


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


def test_an_unreadable_file_is_a_finding(tmp_path) -> None:
    findings = format_check.run(tmp_path, [tmp_path / "missing.py"], None)

    assert len(findings) == 1
    assert "cannot read the file" in findings[0].message
