"""The names check: snake_case functions, CapWords classes, spelled-out names, no hidden builtins."""

from __future__ import annotations

from blusher.checks import names as names_check
from blusher.sources import Source
from helpers import CLEAN_MODULE


def name_findings(text: str) -> list[str]:
    """The messages the names check reports for one source's text."""
    findings = names_check.run([Source("module.py", text)])

    return [finding.message for finding in findings]


def test_a_clean_module_reports_nothing() -> None:
    assert name_findings(CLEAN_MODULE) == []


def test_a_camel_case_function_is_reported() -> None:
    assert any(
        "is not snake_case" in message
        for message in name_findings(
            '"""A module."""\n\n\ndef CamelCase() -> None:\n    """Run."""\n'
        )
    )


def test_a_snake_case_class_is_reported() -> None:
    assert any(
        "is not CapWords" in message
        for message in name_findings(
            '"""A module."""\n\n\nclass small_thing:\n    """A class."""\n'
        )
    )


def test_an_abbreviated_name_is_reported() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run(tmp_value: int) -> None:\n'
        '    """Run one thing."""\n    print(tmp_value)\n'
    )

    assert any(
        "spell `tmp_value` out in full" in message
        for message in name_findings(snippet)
    )


def test_a_one_letter_name_is_reported() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run() -> int:\n    """Count."""\n'
        "    q = 1\n\n    return q\n"
    )

    assert any(
        "spell `q` out in full" in message for message in name_findings(snippet)
    )


def test_a_loop_index_and_coordinates_are_allowed() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run() -> int:\n    """Count."""\n'
        "    total = 0\n\n    for i in range(3):\n        x = i\n        y = 1\n"
        "        total += x + y\n\n    return total\n"
    )

    assert name_findings(snippet) == []


def test_a_unittest_lifecycle_method_is_allowed() -> None:
    snippet = (
        '"""A module."""\n\n\nclass Example:\n    """A case."""\n\n'
        "    def setUp(self) -> None:\n        \"\"\"Set up.\"\"\"\n"
        "        self.value = 1\n"
    )

    assert name_findings(snippet) == []


def test_a_nodevisitor_method_is_allowed() -> None:
    snippet = (
        '"""A module."""\n\n\ndef visit_FunctionDef(node: object) -> None:\n'
        '    """Visit one node."""\n    print(node)\n'
    )

    assert name_findings(snippet) == []


def test_a_name_that_shadows_a_builtin_is_reported() -> None:
    assert any(
        "shadows a Python builtin" in message
        for message in name_findings('"""A module."""\n\n\nid = 1\n')
    )


def test_a_constant_may_be_upper_snake_case() -> None:
    assert name_findings('"""A module."""\n\n\nMAX_SIZE = 1\n') == []


def test_a_finding_names_its_rule() -> None:
    findings = names_check.run(
        [Source("module.py", '"""A module."""\n\n\ntmp = 1\n')]
    )

    assert [finding.rule for finding in findings] == ["abbreviation"]
    assert "[names:abbreviation]" in findings[0].render()


def test_an_ignored_rule_is_dropped() -> None:
    source = Source(
        "module.py",
        '"""A module."""\n\n\ntmp = 1\nid = 2\n',
        ignored=frozenset({"abbreviation"}),
    )

    assert [finding.rule for finding in names_check.run([source])] == [
        "builtin-shadow"
    ]
