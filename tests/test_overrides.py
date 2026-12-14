"""Overrides: which paths a glob covers, which rules it switches off, and what it leaves alone."""

from __future__ import annotations

import io
from pathlib import Path

from blusher.cli import main
from helpers import write_project

UNHINTED = '"""A test."""\n\n\ndef test_something(tmp_path):\n    assert tmp_path\n'
BAD_MODULE = "print(1)\n"


class FakeStdin:
    """A stdin the command can read as bytes, for the `--content` test."""

    def __init__(self, data: bytes) -> None:
        self.buffer = io.BytesIO(data)


def override(pattern: str, rules: list[str]) -> str:
    """A `[tool.blusher]` table with one override for this glob."""
    quoted = ", ".join(f'"{rule}"' for rule in rules)

    return (
        "[tool.blusher]\n"
        "[[tool.blusher.overrides]]\n"
        f'path = "{pattern}"\n'
        f"ignore = [{quoted}]\n"
    )


def test_a_matching_override_switches_its_rules_off(tmp_path: Path) -> None:
    project = write_project(
        tmp_path,
        {"tests/test_x.py": UNHINTED},
        config=override("tests/**", ["type-hints", "abbreviation"]),
    )

    assert main(["check", str(project)]) == 0


def test_without_the_override_the_rule_fires(tmp_path: Path) -> None:
    project = write_project(tmp_path, {"tests/test_x.py": UNHINTED})

    assert main(["check", str(project)]) == 1


def test_removing_one_id_makes_that_rule_fire_again(tmp_path: Path, capsys) -> None:
    project = write_project(
        tmp_path,
        {"tests/test_x.py": UNHINTED},
        config=override("tests/**", ["abbreviation"]),
    )

    assert main(["check", str(project)]) == 1
    assert "no type hint" in capsys.readouterr().out


def test_two_matching_overrides_union_their_ignores(tmp_path: Path) -> None:
    config = (
        "[tool.blusher]\n"
        "[[tool.blusher.overrides]]\n"
        'path = "tests/**"\n'
        'ignore = ["type-hints"]\n'
        "\n"
        "[[tool.blusher.overrides]]\n"
        'path = "tests/test_*.py"\n'
        'ignore = ["abbreviation"]\n'
    )
    project = write_project(tmp_path, {"tests/test_x.py": UNHINTED}, config=config)

    assert main(["check", str(project)]) == 0


def test_an_override_does_not_reach_another_folder(tmp_path: Path, capsys) -> None:
    project = write_project(
        tmp_path,
        {"tests/test_x.py": UNHINTED, "src/module.py": UNHINTED},
        config=override("tests/**", ["type-hints", "abbreviation"]),
    )

    assert main(["check", str(project)]) == 1

    output = capsys.readouterr().out

    assert "src/module.py" in output
    assert "tests/test_x.py" not in output


def test_an_override_leaves_the_other_rules_alone(tmp_path: Path, capsys) -> None:
    project = write_project(
        tmp_path,
        {"tests/bad.py": BAD_MODULE},
        config=override("tests/**", ["type-hints", "abbreviation"]),
    )

    assert main(["check", str(project)]) == 1
    assert "module-docstring" in capsys.readouterr().out


def test_the_glob_is_relative_to_the_config_folder(tmp_path: Path) -> None:
    project = write_project(
        tmp_path,
        {"tests/test_x.py": UNHINTED},
        config=override("tests/**", ["type-hints", "abbreviation"]),
    )

    assert main(["check", str(project / "tests")]) == 0


def test_an_explicit_file_target_honors_the_override(tmp_path: Path) -> None:
    project = write_project(
        tmp_path,
        {"tests/test_x.py": UNHINTED},
        config=override("tests/**", ["type-hints", "abbreviation"]),
    )

    assert main(["check", str(project / "tests" / "test_x.py")]) == 0


def test_content_honors_the_override(tmp_path: Path, monkeypatch) -> None:
    project = write_project(
        tmp_path,
        {},
        config=override("tests/**", ["type-hints", "abbreviation"]),
    )
    path = project / "tests" / "test_x.py"
    monkeypatch.setattr("sys.stdin", FakeStdin(UNHINTED.encode()))

    assert main(["check", "--content", "--path", str(path)]) == 0


def test_a_glob_that_does_not_match_changes_nothing(tmp_path: Path) -> None:
    project = write_project(
        tmp_path,
        {"tests/test_x.py": UNHINTED},
        config=override("src/**", ["type-hints", "abbreviation"]),
    )

    assert main(["check", str(project)]) == 1
