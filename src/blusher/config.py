"""Read `[tool.blusher]` from the nearest `pyproject.toml` that carries one.

Discovery walks up from the target folder until a `pyproject.toml` with a `[tool.blusher]` table is
found; that table is used whole and no key is merged from a file farther up. A table that cannot be
used is an error, never a silent default.

`[[tool.blusher.overrides]]` entries switch individual rule ids off for a glob of paths; their patterns
are matched against the path relative to the folder of the file that carries the table, so a pattern
does not change meaning when a subfolder is the target.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib

else:  # pragma: no cover
    import tomli as tomllib

from blusher.checks import CHECKS
from blusher.settings import (
    DEFAULT_ALLOWED_SHORT_NAMES,
    DEFAULT_DATAFRAME_FACTORIES,
    DEFAULT_LINE_LENGTH,
    KNOWN_RULE_IDS,
    MINIMUM_LINE_LENGTH,
    OPT_IN_RULE_IDS,
)

CONFIG_FILE_NAME = "pyproject.toml"
TOOL_KEY = "tool"
TABLE_KEY = "blusher"
KNOWN_KEYS = {
    "line-length",
    "exclude",
    "checks",
    "overrides",
    "hook-scope",
    "extra-rules",
    "dataframe-factories",
    "allowed-short-names",
    "post-write-feedback",
}
OVERRIDE_KEYS = {"path", "ignore"}
HOOK_SCOPES = ("changed", "repository")


class ConfigError(Exception):
    """A `[tool.blusher]` table that cannot be used, carrying the message a user can act on."""


@dataclass(frozen=True)
class Override:
    """One path-scoped ignore: a glob, and the rule ids it switches off under that glob."""

    path: str
    ignore: tuple[str, ...]


@dataclass(frozen=True)
class Config:
    """The settings the checks run with; the defaults are what a project with no table gets."""

    line_length: int = DEFAULT_LINE_LENGTH
    exclude: tuple[str, ...] = ()
    checks: tuple[str, ...] = tuple(CHECKS)
    overrides: tuple[Override, ...] = ()
    hook_scope: str = "changed"
    extra_rules: tuple[str, ...] = ()
    dataframe_factories: tuple[str, ...] = DEFAULT_DATAFRAME_FACTORIES
    allowed_short_names: tuple[str, ...] = DEFAULT_ALLOWED_SHORT_NAMES
    post_write_feedback: bool = False
    directory: Path | None = field(default=None, compare=False)


def config_file(start: Path) -> Path | None:
    """The nearest `pyproject.toml` that carries a `[tool.blusher]` table, or None."""
    directory = search_folder(start if start.is_dir() else start.parent)

    for candidate_directory in (directory, *directory.parents):
        candidate = candidate_directory / CONFIG_FILE_NAME

        if candidate.is_file() and read_table(candidate) is not None:
            return candidate

    return None


def search_folder(folder: Path) -> Path:
    """The folder made absolute, following links only as far as the last `..`.

    A linked folder keeps the table of the path as named. A `..` means what the filesystem says it
    means, so the part up to the last one is resolved rather than collapsed as text.
    """
    parts = folder.parts

    if ".." in parts:
        cut = len(parts) - parts[::-1].index("..")
        folder = Path(*parts[:cut]).resolve().joinpath(*parts[cut:])

    return Path(os.path.abspath(folder))


def read_table(path: Path) -> dict[str, Any] | None:
    """The `[tool.blusher]` table of one file, or None when it has none; broken TOML is an error."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))

    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error

    table = document.get(TOOL_KEY, {}).get(TABLE_KEY)

    if table is None:
        return None

    if not isinstance(table, dict):
        raise ConfigError(f"[tool.blusher] in {path} must be a table")

    return table


def load_config(start: Path) -> Config:
    """The configuration for a target folder: its nearest table, or the defaults when there is none."""
    path = config_file(start)

    if path is None:
        return Config()

    table = read_table(path)

    if table is None:
        return Config()

    return parse_table(table, path)


def parse_table(table: dict[str, Any], path: Path) -> Config:
    """Validate one `[tool.blusher]` table and turn it into a `Config`."""
    unknown = sorted(set(table) - KNOWN_KEYS)

    if unknown:
        raise ConfigError(
            f"unknown key(s) in [tool.blusher] of {path}: {', '.join(unknown)}; "
            f"the keys are {', '.join(sorted(KNOWN_KEYS))}"
        )

    line_length = table.get("line-length", DEFAULT_LINE_LENGTH)

    if (
        not isinstance(line_length, int)
        or isinstance(line_length, bool)
        or line_length < MINIMUM_LINE_LENGTH
    ):
        raise ConfigError(
            f"line-length in [tool.blusher] of {path} must be an integer of at least "
            f"{MINIMUM_LINE_LENGTH}"
        )

    exclude = table.get("exclude", [])

    if not isinstance(exclude, list) or not all(
        isinstance(pattern, str) for pattern in exclude
    ):
        raise ConfigError(
            f"exclude in [tool.blusher] of {path} must be a list of strings"
        )

    checks = table.get("checks", list(CHECKS))
    unknown_checks = (
        [
            str(name)
            for name in checks
            if not isinstance(name, str) or name not in CHECKS
        ]
        if isinstance(checks, list)
        else []
    )

    if not isinstance(checks, list) or not checks or unknown_checks:
        raise ConfigError(
            f"checks in [tool.blusher] of {path} must be a non-empty list drawn from "
            f"{', '.join(CHECKS)}"
            + (f"; unknown: {', '.join(unknown_checks)}" if unknown_checks else "")
        )

    return Config(
        line_length=line_length,
        exclude=tuple(exclude),
        checks=tuple(checks),
        overrides=parse_overrides(table.get("overrides", []), path),
        hook_scope=parse_hook_scope(table.get("hook-scope", "changed"), path),
        extra_rules=parse_extra_rules(table.get("extra-rules", []), path),
        dataframe_factories=parse_dataframe_factories(
            table.get("dataframe-factories", list(DEFAULT_DATAFRAME_FACTORIES)), path
        ),
        allowed_short_names=parse_short_names(
            table.get("allowed-short-names", list(DEFAULT_ALLOWED_SHORT_NAMES)), path
        ),
        post_write_feedback=parse_post_write_feedback(
            table.get("post-write-feedback", False), path
        ),
        directory=path.parent,
    )


def parse_hook_scope(value: Any, path: Path) -> str:
    """Validate what the Stop hook checks: the files the session wrote, or the repository."""
    if not isinstance(value, str) or value not in HOOK_SCOPES:
        raise ConfigError(
            f"hook-scope in [tool.blusher] of {path} must be one of "
            f"{', '.join(HOOK_SCOPES)}"
        )

    return value


def parse_extra_rules(value: Any, path: Path) -> tuple[str, ...]:
    """Validate `extra-rules`: a list of opt-in rule ids, each one known."""
    unknown = (
        [
            str(rule)
            for rule in value
            if not isinstance(rule, str) or rule not in OPT_IN_RULE_IDS
        ]
        if isinstance(value, list)
        else []
    )

    if not isinstance(value, list) or unknown:
        raise ConfigError(
            f"extra-rules in [tool.blusher] of {path} must be a list drawn from "
            f"{', '.join(OPT_IN_RULE_IDS)}"
            + (f"; unknown: {', '.join(unknown)}" if unknown else "")
        )

    return tuple(dict.fromkeys(value))


def parse_dataframe_factories(value: Any, path: Path) -> tuple[str, ...]:
    """Validate `dataframe-factories`: a list of non-empty call names."""
    if not isinstance(value, list) or not all(
        isinstance(name, str) and name.strip() for name in value
    ):
        raise ConfigError(
            f"dataframe-factories in [tool.blusher] of {path} must be a list of non-empty names"
        )

    return tuple(name.strip() for name in value)


def parse_short_names(value: Any, path: Path) -> tuple[str, ...]:
    """Validate `allowed-short-names`: a list of single characters; empty means none are allowed."""
    if not isinstance(value, list) or not all(
        isinstance(name, str) and len(name) == 1 for name in value
    ):
        raise ConfigError(
            f"allowed-short-names in [tool.blusher] of {path} must be a list of one-character names"
        )

    return tuple(value)


def parse_post_write_feedback(value: Any, path: Path) -> bool:
    """Validate `post-write-feedback`: a boolean, off by default."""
    if not isinstance(value, bool):
        raise ConfigError(
            f"post-write-feedback in [tool.blusher] of {path} must be true or false"
        )

    return value


def parse_overrides(value: Any, path: Path) -> tuple[Override, ...]:
    """Validate `[[tool.blusher.overrides]]` and turn every entry into an `Override`."""
    if not isinstance(value, list):
        raise ConfigError(
            f"overrides in [tool.blusher] of {path} must be an array of tables"
        )

    overrides: list[Override] = []

    for index, entry in enumerate(value, start=1):
        overrides.append(parse_override(entry, path, index))

    return tuple(overrides)


def parse_override(entry: Any, path: Path, index: int) -> Override:
    """Validate one override table; every problem names the entry by position."""
    if not isinstance(entry, dict):
        raise ConfigError(
            f"overrides[{index}] in [tool.blusher] of {path} must be a table"
        )

    unknown = sorted(set(entry) - OVERRIDE_KEYS)

    if unknown:
        raise ConfigError(
            f"unknown key(s) in overrides[{index}] of {path}: {', '.join(unknown)}; "
            f"the keys are {', '.join(sorted(OVERRIDE_KEYS))}"
        )

    pattern = entry.get("path")

    if not isinstance(pattern, str) or not pattern:
        raise ConfigError(
            f"overrides[{index}] in [tool.blusher] of {path} needs a non-empty path glob"
        )

    ignore = entry.get("ignore")
    known = sorted(KNOWN_RULE_IDS)
    unknown_rules = (
        [str(rule) for rule in ignore if not isinstance(rule, str) or rule not in KNOWN_RULE_IDS]
        if isinstance(ignore, list)
        else []
    )

    if not isinstance(ignore, list) or not ignore or unknown_rules:
        raise ConfigError(
            f"ignore in overrides[{index}] of {path} must be a non-empty list of rule ids"
            + (f"; unknown: {', '.join(unknown_rules)}" if unknown_rules else "")
            + f"; the ids are {', '.join(known)}"
        )

    return Override(path=pattern, ignore=tuple(ignore))
