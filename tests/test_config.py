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


def test_overrides_are_parsed(tmp_path: Path) -> None:
    config = (
        "[tool.blusher]\n"
        "[[tool.blusher.overrides]]\n"
        'path = "tests/**"\n'
        'ignore = ["type-hints", "abbreviation"]\n'
    )
    loaded = load_config(write_project(tmp_path, {}, config=config))

    assert loaded.overrides[0].path == "tests/**"
    assert loaded.overrides[0].ignore == ("type-hints", "abbreviation")
    assert loaded.directory == tmp_path


def test_an_unknown_key_in_an_override_is_an_error(tmp_path: Path) -> None:
    config = (
        "[tool.blusher]\n"
        "[[tool.blusher.overrides]]\n"
        'path = "tests/**"\n'
        'ignore = ["type-hints"]\n'
        'colour = "red"\n'
    )

    with pytest.raises(ConfigError, match="colour"):
        load_config(write_project(tmp_path, {}, config=config))


def test_an_override_without_a_path_is_an_error(tmp_path: Path) -> None:
    config = (
        "[tool.blusher]\n"
        "[[tool.blusher.overrides]]\n"
        'ignore = ["type-hints"]\n'
    )

    with pytest.raises(ConfigError, match="non-empty path"):
        load_config(write_project(tmp_path, {}, config=config))


def test_an_override_without_ignore_is_an_error(tmp_path: Path) -> None:
    config = (
        "[tool.blusher]\n"
        "[[tool.blusher.overrides]]\n"
        'path = "tests/**"\n'
        "ignore = []\n"
    )

    with pytest.raises(ConfigError, match="non-empty list of rule ids"):
        load_config(write_project(tmp_path, {}, config=config))


def test_an_unknown_rule_id_is_an_error_and_is_named(tmp_path: Path) -> None:
    config = (
        "[tool.blusher]\n"
        "[[tool.blusher.overrides]]\n"
        'path = "tests/**"\n'
        'ignore = ["typo-rule"]\n'
    )

    with pytest.raises(ConfigError, match="typo-rule"):
        load_config(write_project(tmp_path, {}, config=config))


def test_overrides_must_be_an_array(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="array of tables"):
        load_config(write_project(tmp_path, {}, config="[tool.blusher]\noverrides = 1\n"))


def test_a_version_0_1_table_still_works(tmp_path: Path) -> None:
    loaded = load_config(write_project(tmp_path, {}, config="[tool.blusher]\n"))

    assert loaded.overrides == ()


def test_hook_scope_defaults_to_changed(tmp_path: Path) -> None:
    assert load_config(write_project(tmp_path, {})).hook_scope == "changed"


def test_hook_scope_repository_is_parsed(tmp_path: Path) -> None:
    loaded = load_config(
        write_project(tmp_path, {}, config='[tool.blusher]\nhook-scope = "repository"\n')
    )

    assert loaded.hook_scope == "repository"


def test_an_unknown_hook_scope_is_an_error(tmp_path: Path) -> None:
    config = '[tool.blusher]\nhook-scope = "everything"\n'

    with pytest.raises(ConfigError, match="hook-scope"):
        load_config(write_project(tmp_path, {}, config=config))


def test_extra_rules_are_parsed(tmp_path: Path) -> None:
    config = '[tool.blusher]\nextra-rules = ["dataframe-name"]\n'
    loaded = load_config(write_project(tmp_path, {}, config=config))

    assert loaded.extra_rules == ("dataframe-name",)


def test_an_unknown_extra_rule_is_an_error_and_is_named(tmp_path: Path) -> None:
    config = '[tool.blusher]\nextra-rules = ["spelling"]\n'

    with pytest.raises(ConfigError, match="spelling"):
        load_config(write_project(tmp_path, {}, config=config))


def test_dataframe_factories_default_to_the_readers(tmp_path: Path) -> None:
    loaded = load_config(write_project(tmp_path, {}))

    assert "read_csv" in loaded.dataframe_factories
    assert "DataFrame" in loaded.dataframe_factories


def test_dataframe_factories_can_be_replaced(tmp_path: Path) -> None:
    config = '[tool.blusher]\ndataframe-factories = ["make_frame"]\n'
    loaded = load_config(write_project(tmp_path, {}, config=config))

    assert loaded.dataframe_factories == ("make_frame",)


def test_a_dataframe_factory_must_be_a_non_empty_name(tmp_path: Path) -> None:
    config = '[tool.blusher]\ndataframe-factories = [""]\n'

    with pytest.raises(ConfigError, match="dataframe-factories"):
        load_config(write_project(tmp_path, {}, config=config))


def test_allowed_short_names_default_to_the_notation(tmp_path: Path) -> None:
    loaded = load_config(write_project(tmp_path, {}))

    assert loaded.allowed_short_names == ("i", "j", "k", "x", "y", "z")


def test_allowed_short_names_may_be_empty(tmp_path: Path) -> None:
    config = "[tool.blusher]\nallowed-short-names = []\n"
    loaded = load_config(write_project(tmp_path, {}, config=config))

    assert loaded.allowed_short_names == ()


def test_a_short_name_must_be_one_character(tmp_path: Path) -> None:
    config = '[tool.blusher]\nallowed-short-names = ["xy"]\n'

    with pytest.raises(ConfigError, match="allowed-short-names"):
        load_config(write_project(tmp_path, {}, config=config))


def test_write_feedback_is_off_by_default(tmp_path: Path) -> None:
    assert load_config(write_project(tmp_path, {})).post_write_feedback is False


def test_write_feedback_is_parsed(tmp_path: Path) -> None:
    config = "[tool.blusher]\npost-write-feedback = true\n"
    loaded = load_config(write_project(tmp_path, {}, config=config))

    assert loaded.post_write_feedback is True


def test_write_feedback_must_be_a_boolean(tmp_path: Path) -> None:
    config = '[tool.blusher]\npost-write-feedback = "yes"\n'

    with pytest.raises(ConfigError, match="post-write-feedback"):
        load_config(write_project(tmp_path, {}, config=config))


def test_config_discovery_resolves_relative_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_project(tmp_path, {}, config="[tool.blusher]\nline-length = 110\n")
    child = tmp_path / "src"
    child.mkdir()
    monkeypatch.chdir(child)

    assert config_file(Path(".")) is not None
    assert load_config(Path(".")).line_length == 110


def test_a_linked_folder_keeps_the_table_of_the_path_as_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = write_project(tmp_path / "project", {}, config="[tool.blusher]\nline-length = 110\n")
    shared = tmp_path / "shared"
    shared.mkdir()
    (project / "shared").symlink_to(shared, target_is_directory=True)
    monkeypatch.chdir(project)

    assert load_config(Path("shared")).line_length == 110


def test_a_pyproject_that_is_not_utf_8_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_bytes(b"[tool.blusher]\n# \xff\n")

    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path)


def test_dot_dot_after_a_link_follows_the_filesystem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    here = write_project(tmp_path / "here", {}, config="[tool.blusher]\nline-length = 90\n")
    other = write_project(tmp_path / "other", {}, config="[tool.blusher]\nline-length = 110\n")
    (other / "folder").mkdir()
    (here / "link").symlink_to(other / "folder", target_is_directory=True)
    monkeypatch.chdir(here)

    assert load_config(Path("link/..")).line_length == 110
