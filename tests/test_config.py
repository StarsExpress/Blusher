"""The `[tool.blusher]` table: defaults, nearest wins, and a problem is an error."""

from __future__ import annotations

from pathlib import Path

import pytest

from blusher.config import Config, ConfigError, config_file, load_config
from helpers import CLEAN_MODULE, write_project


def test_no_table_means_the_defaults(tmp_path: Path) -> None:
    write_project(tmp_path, {"module.py": CLEAN_MODULE}, config="[project]\nname = 'x'\n")

    assert load_config(tmp_path) == Config()


def test_no_pyproject_at_all_means_the_defaults(tmp_path: Path) -> None:
    folder = tmp_path / "deep" / "folder"
    folder.mkdir(parents=True)

    assert config_file(folder) is None
    assert load_config(folder) == Config()


def test_the_nearest_pyproject_wins(tmp_path: Path) -> None:
    parent = write_project(tmp_path, {}, config="[tool.blusher]\nline-length = 120\n")
    child = parent / "child"
    child.mkdir()
    (child / "pyproject.toml").write_text(
        "[tool.blusher]\nline-length = 90\n", encoding="utf-8"
    )

    assert load_config(child).line_length == 90


def test_a_parent_table_supplies_the_defaults(tmp_path: Path) -> None:
    parent = write_project(tmp_path, {}, config="[tool.blusher]\nline-length = 120\n")
    child = parent / "child"
    child.mkdir()

    assert load_config(child).line_length == 120


def test_an_unknown_key_is_an_error(tmp_path: Path) -> None:
    write_project(tmp_path, {}, config="[tool.blusher]\ncolour = 'red'\n")

    with pytest.raises(ConfigError, match="colour"):
        load_config(tmp_path)


def test_a_bad_line_length_is_an_error(tmp_path: Path) -> None:
    write_project(tmp_path, {}, config='[tool.blusher]\nline-length = "wide"\n')

    with pytest.raises(ConfigError, match="line-length"):
        load_config(tmp_path)


def test_an_unknown_check_name_is_an_error(tmp_path: Path) -> None:
    write_project(tmp_path, {}, config='[tool.blusher]\nchecks = ["spelling"]\n')

    with pytest.raises(ConfigError, match="spelling"):
        load_config(tmp_path)


def test_exclude_must_be_a_list_of_strings(tmp_path: Path) -> None:
    write_project(tmp_path, {}, config='[tool.blusher]\nexclude = "tests"\n')

    with pytest.raises(ConfigError, match="exclude"):
        load_config(tmp_path)


def test_a_table_that_is_not_a_table_is_an_error(tmp_path: Path) -> None:
    write_project(tmp_path, {}, config="[tool]\nblusher = 5\n")

    with pytest.raises(ConfigError, match="must be a table"):
        load_config(tmp_path)


def test_broken_toml_is_an_error(tmp_path: Path) -> None:
    write_project(tmp_path, {}, config="[tool.blusher\n")

    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path)
