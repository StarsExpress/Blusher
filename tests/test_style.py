"""The style check: one test per rule, and a clean module that breaks none of them."""

from __future__ import annotations

from blusher.checks import style as style_check
from blusher.config import Config
from blusher.sources import Source
from helpers import CLEAN_MODULE


def style_findings(text: str, line_length: int = 100) -> list[str]:
    """The messages the style check reports for one source's text."""
    findings = style_check.run(
        [Source("module.py", text)], Config(line_length=line_length)
    )

    return [finding.message for finding in findings]


def test_a_clean_module_reports_nothing() -> None:
    assert style_findings(CLEAN_MODULE) == []


def test_a_module_without_a_docstring_is_reported() -> None:
    assert "start the module with a docstring" in style_findings("print(1)\n")


def test_a_missing_parameter_and_return_hint_is_reported() -> None:
    snippet = (
        '"""A module."""\n\n\ndef add(first, second):\n'
        '    """Add two."""\n    return first + second\n'
    )
    reported = style_findings(snippet)

    assert any("no type hint for" in message for message in reported)
    assert any("no return type hint" in message for message in reported)


def test_a_branch_without_a_blank_line_above_is_reported() -> None:
    snippet = (
        '"""A module."""\n\n\ndef choose(flag: bool) -> int:\n'
        '    """Choose."""\n    if flag:\n        return 1\n    else:\n        return 2\n'
    )

    assert any("before `else`" in message for message in style_findings(snippet))


def test_a_long_line_is_reported() -> None:
    snippet = '"""A module."""\n\n\nLONG_VALUE = "' + "x" * 60 + '"\n'

    assert any(
        "keep it at 40 or fewer" in message
        for message in style_findings(snippet, line_length=40)
    )


def test_a_comment_without_a_period_is_reported() -> None:
    assert any(
        "end the comment with a period" in message
        for message in style_findings('"""A module."""\n\n# spilled\n')
    )


def test_a_docstring_paragraph_without_a_period_is_reported() -> None:
    snippet = '"""A module."""\n\n\ndef run() -> None:\n    """does a thing"""\n'

    assert any(
        "end the docstring paragraph" in message
        for message in style_findings(snippet)
    )


def test_a_constant_below_the_functions_is_reported() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run() -> int:\n    """One."""\n    return 1\n\n\nVALUE = 2\n'
    )

    assert any(
        "move the constant above the functions" in message
        for message in style_findings(snippet)
    )


def test_a_wall_of_statements_is_reported() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run() -> int:\n    """Steps."""\n'
        "    first = 1\n    second = 2\n    third = 3\n    fourth = 4\n"
        "    fifth = 5\n    sixth = 6\n    seventh = 7\n\n"
        "    return first + second + third + fourth + fifth + sixth + seventh\n"
    )

    assert any(
        "more than 6 statements in a row" in message
        for message in style_findings(snippet)
    )


def test_an_unparsable_source_is_reported() -> None:
    findings = style_check.run([Source("module.py", "def broken(:\n")])

    assert [finding.rule for finding in findings] == ["syntax"]


def test_an_ignored_rule_is_dropped() -> None:
    source = Source(
        "module.py",
        "print(1)\n",
        ignored=frozenset({"module-docstring"}),
    )

    assert style_check.run([source]) == []
