"""The names check: snake_case functions, CapWords classes, spelled-out names, no hidden builtins."""

from __future__ import annotations

from blusher.checks import names as names_check
from blusher.config import Config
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


DATAFRAME_MODULE = (
    '"""A module."""\n\n\ndef load() -> None:\n    """Load."""\n'
    '    stats = pd.read_excel("a.xlsx")\n'
    "    df = pd.DataFrame()\n"
    '    season_df = pd.read_excel("a.xlsx")\n'
    '    sheets = pd.read_excel("a.xlsx", sheet_name=None)\n'
)


def dataframe_findings(text: str, **settings) -> list[str]:
    """The messages the names check reports with the DataFrame rule on."""
    config = Config(extra_rules=("dataframe-name",), **settings)
    findings = names_check.run([Source("module.py", text)], config)

    return [finding.message for finding in findings]


def test_the_dataframe_rule_is_off_by_default() -> None:
    assert name_findings(DATAFRAME_MODULE) == []


def test_a_dataframe_reader_name_must_end_in_df() -> None:
    reported = dataframe_findings(DATAFRAME_MODULE)

    assert "`stats` should end in `_df`" in reported
    assert "`df` is too short; name it after what it holds" in reported
    assert len(reported) == 2


def test_a_dataframe_name_ending_in_df_is_clean() -> None:
    assert "`season_df` should end in `_df`" not in dataframe_findings(
        DATAFRAME_MODULE
    )


def test_a_dict_returning_reader_is_exempt() -> None:
    assert not any(
        "`sheets`" in message for message in dataframe_findings(DATAFRAME_MODULE)
    )


def test_the_factory_list_can_be_extended() -> None:
    snippet = (
        '"""A module."""\n\n\ndef load() -> None:\n    """Load."""\n'
        "    frame = make_frame()\n"
    )

    assert dataframe_findings(snippet, dataframe_factories=("make_frame",)) == [
        "`frame` should end in `_df`"
    ]


CLASS_ATTRIBUTES = (
    '"""A module."""\n\n\nclass User:\n    """A model."""\n\n'
    "    id = Column(Integer)\n"
    '    type: str = "user"\n\n'
    "    def method(self) -> None:\n        \"\"\"Do.\"\"\"\n        id = 3\n"
)


def test_a_class_body_attribute_does_not_shadow_a_builtin() -> None:
    findings = names_check.run([Source("module.py", CLASS_ATTRIBUTES)])
    shadows = [finding for finding in findings if finding.rule == "builtin-shadow"]

    assert len(shadows) == 1
    assert shadows[0].line == 12


def test_a_module_level_name_still_shadows_a_builtin() -> None:
    findings = names_check.run([Source("module.py", '"""A module."""\n\n\nid = 1\n')])

    assert [finding.rule for finding in findings] == ["builtin-shadow"]


def test_an_allowlisted_short_name_is_clean() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run() -> int:\n    """Count."""\n'
        "    q = 1\n\n    return q\n"
    )
    config = Config(allowed_short_names=("q",))

    assert names_check.run([Source("module.py", snippet)], config) == []


def test_an_empty_allowlist_reports_every_short_name() -> None:
    snippet = (
        '"""A module."""\n\n\ndef run() -> int:\n    """Count."""\n'
        "    x = 1\n\n    return x\n"
    )
    config = Config(allowed_short_names=())
    findings = names_check.run([Source("module.py", snippet)], config)

    assert [finding.message for finding in findings] == ["spell `x` out in full"]
