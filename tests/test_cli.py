"""The command: exit 0 clean, 1 findings, 2 did not run, and the flags choose the checks."""

from __future__ import annotations

from pathlib import Path

from blusher.cli import main
from helpers import CLEAN_MODULE, write_project


def test_a_clean_project_exits_zero(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {"module.py": CLEAN_MODULE})

    assert main(["check", str(tmp_path)]) == 0
    assert "clean" in capsys.readouterr().out


def test_a_finding_exits_one_and_names_the_file_and_check(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {"module.py": "print(1)\n"})

    assert main(["check", str(tmp_path)]) == 1

    output = capsys.readouterr().out

    assert "module.py" in output
    assert "[style]" in output


def test_a_missing_path_exits_two(tmp_path: Path, capsys) -> None:
    assert main(["check", str(tmp_path / "missing")]) == 2
    assert "no such path" in capsys.readouterr().err


def test_a_broken_table_exits_two(tmp_path: Path, capsys) -> None:
    write_project(tmp_path, {"module.py": CLEAN_MODULE}, config="[tool.blusher]\nnope = 1\n")

    assert main(["check", str(tmp_path)]) == 2
    assert "nope" in capsys.readouterr().err


def test_one_flag_runs_only_that_check(tmp_path: Path) -> None:
    write_project(tmp_path, {"module.py": "print(1)\n"})

    assert main(["check", str(tmp_path), "--names"]) == 0
    assert main(["check", str(tmp_path), "--style"]) == 1


def test_the_configuration_chooses_the_default_checks(tmp_path: Path) -> None:
    config = '[tool.blusher]\nchecks = ["names"]\n'
    write_project(tmp_path, {"module.py": "print(1)\n"}, config=config)

    assert main(["check", str(tmp_path)]) == 0


def test_an_excluded_file_is_not_read(tmp_path: Path) -> None:
    config = '[tool.blusher]\nexclude = ["module.py"]\n'
    write_project(tmp_path, {"module.py": "print(1)\n"}, config=config)

    assert main(["check", str(tmp_path)]) == 0


def test_checking_one_file_checks_it(tmp_path: Path) -> None:
    project = write_project(tmp_path, {"module.py": "print(1)\n"})

    assert main(["check", str(project / "module.py")]) == 1
