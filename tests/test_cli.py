"""The command: targets, content mode, exit codes, rule ids and the choice of checks."""

from __future__ import annotations

import io
import json
from pathlib import Path

from blusher.cli import main
from helpers import CLEAN_MODULE, write_project

BAD_MODULE = "print(1)\n"


class FakeStdin:
    """A stdin the command can read as bytes or text, for the content and hook tests."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.buffer = io.BytesIO(data)

    def read(self) -> str:
        """The text a JSON reader expects; invalid UTF-8 fails here, as it would in a real pipe."""
        return self.data.decode("utf-8")


def run_content(monkeypatch, data: bytes, *arguments: str) -> int:
    """Run `check --content` with this stdin and these extra arguments."""
    monkeypatch.setattr("sys.stdin", FakeStdin(data))

    return main(["check", "--content", *arguments])


def test_a_clean_project_exits_zero(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {"module.py": CLEAN_MODULE})

    assert main(["check", str(tmp_path)]) == 0
    assert "clean" in capsys.readouterr().out


def test_a_finding_exits_one_and_names_the_file_and_rule(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})

    assert main(["check", str(tmp_path)]) == 1

    output = capsys.readouterr().out

    assert "module.py" in output
    assert "[style:module-docstring]" in output


def test_a_missing_path_exits_two(tmp_path: Path, capsys) -> None:
    assert main(["check", str(tmp_path / "missing")]) == 2
    assert "no such path" in capsys.readouterr().err


def test_a_broken_table_exits_two(tmp_path: Path, capsys) -> None:
    write_project(
        tmp_path, {"module.py": CLEAN_MODULE}, config="[tool.blusher]\nnope = 1\n"
    )

    assert main(["check", str(tmp_path)]) == 2
    assert "nope" in capsys.readouterr().err


def test_one_flag_runs_only_that_check(tmp_path: Path) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})

    assert main(["check", str(tmp_path), "--names"]) == 0
    assert main(["check", str(tmp_path), "--style"]) == 1


def test_the_configuration_chooses_the_default_checks(tmp_path: Path) -> None:
    config = '[tool.blusher]\nchecks = ["names"]\n'
    write_project(tmp_path, {"module.py": BAD_MODULE}, config=config)

    assert main(["check", str(tmp_path)]) == 0


def test_a_folder_with_nothing_left_after_exclude_exits_two(
    tmp_path: Path, capsys
) -> None:
    config = '[tool.blusher]\nexclude = ["module.py"]\n'
    write_project(tmp_path, {"module.py": BAD_MODULE}, config=config)

    assert main(["check", str(tmp_path)]) == 2
    assert "no Python files" in capsys.readouterr().err


def test_a_file_target_checks_only_that_file(tmp_path: Path, capsys) -> None:
    project = write_project(
        tmp_path,
        {"good.py": CLEAN_MODULE, "bad.py": BAD_MODULE},
    )

    assert main(["check", str(project / "good.py")]) == 0

    output = capsys.readouterr().out

    assert "1 file(s) checked" in output
    assert "bad.py" not in output


def test_a_broken_file_named_directly_reports_only_it(tmp_path: Path, capsys) -> None:
    project = write_project(
        tmp_path,
        {"bad.py": BAD_MODULE, "other.py": "print(2)\n"},
    )

    assert main(["check", str(project / "bad.py")]) == 1

    output = capsys.readouterr().out

    assert "bad.py" in output
    assert "other.py" not in output


def test_a_file_target_shows_the_path_as_the_caller_wrote_it(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    monkeypatch.chdir(tmp_path)

    assert main(["check", "module.py"]) == 1
    assert "module.py:1:1:" in capsys.readouterr().out


def test_an_excluded_file_named_directly_is_still_checked(
    tmp_path: Path, capsys
) -> None:
    config = '[tool.blusher]\nexclude = ["module.py"]\n'
    project = write_project(tmp_path, {"module.py": BAD_MODULE}, config=config)

    assert main(["check", str(project / "module.py")]) == 1
    assert "module.py" in capsys.readouterr().out


def test_a_non_python_file_target_exits_two(tmp_path: Path, capsys) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("hello\n", encoding="utf-8")

    assert main(["check", str(path)]) == 2
    assert "not a Python file" in capsys.readouterr().err


def test_a_folder_without_python_files_exits_two(tmp_path: Path, capsys) -> None:
    assert main(["check", str(tmp_path)]) == 2
    assert "no Python files" in capsys.readouterr().err


def test_a_format_finding_prints_its_rule(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {"module.py": '"""A module.""" \n'})

    assert main(["check", str(tmp_path), "--format"]) == 1
    assert "[format:trailing-whitespace]" in capsys.readouterr().out


def test_an_unparsable_file_stays_a_finding(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {"module.py": "def broken(:\n"})

    assert main(["check", str(tmp_path), "--style"]) == 1
    assert "[style:syntax]" in capsys.readouterr().out


def test_content_is_checked_as_the_named_path(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    path = tmp_path / "module.py"

    assert run_content(monkeypatch, BAD_MODULE.encode(), "--path", str(path)) == 1

    output = capsys.readouterr().out

    assert "module.py:1:1: [style:module-docstring]" in output
    assert "1 file(s) checked" in output


def test_clean_content_exits_zero(tmp_path: Path, monkeypatch, capsys) -> None:
    path = tmp_path / "module.py"

    assert run_content(monkeypatch, CLEAN_MODULE.encode(), "--path", str(path)) == 0
    assert "clean, 1 file(s) checked" in capsys.readouterr().out


def test_content_without_a_path_exits_two(monkeypatch, capsys) -> None:
    assert run_content(monkeypatch, BAD_MODULE.encode()) == 2
    assert "--content needs --path" in capsys.readouterr().err


def test_content_with_a_positional_target_exits_two(tmp_path: Path, monkeypatch, capsys) -> None:
    (tmp_path / "module.py").write_text(CLEAN_MODULE, encoding="utf-8")
    assert (
        run_content(
            monkeypatch,
            BAD_MODULE.encode(),
            "--path",
            str(tmp_path / "module.py"),
            str(tmp_path),
        )
        == 2
    )
    assert "no positional target" in capsys.readouterr().err


def test_content_for_a_non_python_path_exits_two(tmp_path: Path, monkeypatch, capsys) -> None:
    assert (
        run_content(monkeypatch, BAD_MODULE.encode(), "--path", str(tmp_path / "notes.txt"))
        == 2
    )
    assert "must name a Python file" in capsys.readouterr().err


def test_content_that_is_not_utf8_exits_two(tmp_path: Path, monkeypatch, capsys) -> None:
    path = tmp_path / "module.py"

    assert run_content(monkeypatch, b"\xff\xfe", "--path", str(path)) == 2
    assert "cannot read stdin" in capsys.readouterr().err


def test_a_path_without_content_exits_two() -> None:
    assert main(["check", "--path", "module.py"]) == 2


def test_the_dataframe_rule_is_enabled_by_config(tmp_path: Path, capsys) -> None:
    config = '[tool.blusher]\nextra-rules = ["dataframe-name"]\n'
    module = (
        '"""A module."""\n\n\ndef load() -> None:\n'
        '    """Load."""\n    stats = pd.read_csv("a.csv")\n'
    )
    write_project(tmp_path, {"app.py": module}, config=config)

    assert main(["check", str(tmp_path)]) == 1
    assert "[names:dataframe-name]" in capsys.readouterr().out


def test_write_feedback_exits_two_with_the_findings_on_stderr(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    write_project(
        tmp_path,
        {"module.py": "print(1)\n"},
        config='[tool.blusher]\npost-write-feedback = true\n',
    )
    monkeypatch.setattr(
        "sys.stdin",
        FakeStdin(
            json.dumps(
                {
                    "hook_event_name": "PostToolUse",
                    "cwd": str(tmp_path),
                    "session_id": "s1",
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(tmp_path / "module.py")},
                }
            ).encode()
        ),
    )

    assert main(["hook", "--mark"]) == 2

    captured = capsys.readouterr()

    assert "module.py:1:1: [style:module-docstring]" in captured.err
    assert captured.out == ""


def test_a_clean_write_exits_zero_and_prints_nothing(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    write_project(
        tmp_path,
        {"module.py": CLEAN_MODULE},
        config='[tool.blusher]\npost-write-feedback = true\n',
    )
    monkeypatch.setattr(
        "sys.stdin",
        FakeStdin(
            json.dumps(
                {
                    "hook_event_name": "PostToolUse",
                    "cwd": str(tmp_path),
                    "session_id": "s1",
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(tmp_path / "module.py")},
                }
            ).encode()
        ),
    )

    assert main(["hook", "--mark"]) == 0

    captured = capsys.readouterr()

    assert captured.err == ""
    assert captured.out == ""


def test_a_file_that_is_not_utf_8_is_reported_as_unreadable(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {})
    (tmp_path / "module.py").write_bytes(b'name = "\xff"\n')

    assert main(["check", str(tmp_path)]) == 1
    assert "unreadable" in capsys.readouterr().out
