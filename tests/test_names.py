"""The names check: snake_case functions, CapWords classes, spelled-out names, no hidden builtins."""

from __future__ import annotations

from blusher.checks import names as names_check
from helpers import CLEAN_MODULE


def name_findings(tmp_path, text: str) -> list[str]:
    """The messages the names check reports for one file's text."""
    path = tmp_path / "module.py"
    path.write_text(text, encoding="utf-8")
    findings = names_check.run(tmp_path, [path], None)

    return [finding.message for finding in findings]


def test_a_clean_module_reports_nothing(tmp_path) -> None:
    assert name_findings(tmp_path, CLEAN_MODULE) == []


def test_a_camel_case_function_is_reported(tmp_path) -> None:
    assert any(
        "is not snake_case" in message
        for message in name_findings(
            tmp_path, '"""A module."""\n\n\ndef CamelCase() -> None:\n    """Run."""\n'
        )
    )


def test_a_snake_case_class_is_reported(tmp_path) -> None:
    assert any(
        "is not CapWords" in message
        for message in name_findings(
            tmp_path,
            '"""A module."""\n\n\nclass small_thing:\n    """A class."""\n',
        )
    )


def test_an_abbreviated_name_is_reported(tmp_path) -> None:
    snippet = (
        '"""A module."""\n\n\ndef run(tmp_value: int) -> None:\n'
        '    """Run one thing."""\n    print(tmp_value)\n'
    )

    assert any("spell `tmp_value` out in full" in message for message in name_findings(
        tmp_path, snippet
    ))


def test_a_one_letter_name_is_reported(tmp_path) -> None:
    snippet = (
        '"""A module."""\n\n\ndef run() -> int:\n    """Count."""\n'
        "    i = 1\n\n    return i\n"
    )

    assert any("spell `i` out in full" in message for message in name_findings(
        tmp_path, snippet
    ))


def test_a_name_that_shadows_a_builtin_is_reported(tmp_path) -> None:
    assert any(
        "shadows a Python builtin" in message
        for message in name_findings(tmp_path, '"""A module."""\n\n\nid = 1\n')
    )


def test_a_constant_may_be_upper_snake_case(tmp_path) -> None:
    assert name_findings(tmp_path, '"""A module."""\n\n\nMAX_SIZE = 1\n') == []
