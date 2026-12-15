"""Read `[tool.blusher]` from the nearest `pyproject.toml` that carries one.

Discovery walks up from the target folder until a `pyproject.toml` with a `[tool.blusher]` table is
found; that table is used whole and no key is merged from a file farther up. A table that cannot be
used is an error, never a silent default.

`[[tool.blusher.overrides]]` entries switch individual rule ids off for a glob of paths; their patterns
are matched against the path relative to the folder of the file that carries the table, so a pattern
does not change meaning when a subfolder is the target.
"""

from __future__ import annotations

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
    DEFAULT_LINE_LENGTH,
    KNOWN_RULE_IDS,
    MINIMUM_LINE_LENGTH,
)

CONFIG_FILE_NAME = "pyproject.toml"
TOOL_KEY = "tool"
TABLE_KEY = "blusher"
KNOWN_KEYS = {"line-length", "exclude", "checks", "overrides", "hook-scope"}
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
    directory: Path | None = field(default=None, compare=False)


def config_file(start: Path) -> Path | None:
    """The nearest `pyproject.toml` that carries a `[tool.blusher]` table, or None."""
    directory = start if start.is_dir() else start.parent

    for candidate_directory in (directory, *directory.parents):
        candidate = candidate_directory / CONFIG_FILE_NAME

        if candidate.is_file() and read_table(candidate) is not None:
            return candidate

    return None


def read_table(path: Path) -> dict[str, Any] | None:
    """The `[tool.blusher]` table of one file, or None when it has none; broken TOML is an error."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))

    except (OSError, tomllib.TOMLDecodeError) as error:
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
