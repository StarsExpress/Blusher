"""The style check: one test per rule, and a clean module that breaks none of them."""

from __future__ import annotations

from blusher.checks import style as style_check
from blusher.config import Config
from blusher.sources import Source
from helpers import CLEAN_MODULE


def style_rules(text: str) -> list[str]:
    """The rule ids the style check reports for one source's text."""
    findings = style_check.run([Source("module.py", text)])

    return [finding.rule for finding in findings]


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


BLANK_AFTER_NESTED = (
    '"""A module."""\n\n\ndef run(first: bool, second: bool) -> None:\n'
    '    """Run."""\n    if first:\n        return\n'
)


def test_a_nested_block_must_be_followed_by_a_blank_line() -> None:
    snippet = BLANK_AFTER_NESTED + "    if second:\n        return\n"

    assert "blank-after-nested" in style_rules(snippet)


def test_a_blank_line_after_the_nested_block_is_clean() -> None:
    snippet = BLANK_AFTER_NESTED + "\n    if second:\n        return\n"

    assert "blank-after-nested" not in style_rules(snippet)


def test_a_simple_statement_after_a_nested_block_is_flagged_too() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run(first: bool) -> int:\n    """Run."""\n'
        "    if first:\n        return 1\n    value = 2\n\n    return value\n"
    )

    assert "blank-after-nested" in style_rules(snippet)


def test_a_module_level_block_is_not_nested() -> None:
    snippet = (
        '"""A module."""\n\nif True:\n    VALUE = 1\n'
        "if False:\n    VALUE = 2\n"
    )

    assert "blank-after-nested" not in style_rules(snippet)


def test_a_comment_is_not_the_blank_line() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run(first: bool) -> int:\n    """Run."""\n'
        "    if first:\n        return 1\n    # note.\n    return 2\n"
    )

    assert "blank-after-nested" in style_rules(snippet)


def test_a_nested_definition_after_another_is_flagged() -> None:
    snippet = (
        '"""A module."""\n\n\ndef outer() -> None:\n    """Outer."""\n\n'
        '    def inner() -> None:\n        """Inner."""\n'
        '    def second() -> None:\n        """Second."""\n'
    )

    assert "blank-after-nested" in style_rules(snippet)


def test_a_nested_block_at_the_end_of_its_block_is_clean() -> None:
    snippet = BLANK_AFTER_NESTED

    assert "blank-after-nested" not in style_rules(snippet)
