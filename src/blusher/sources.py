"""Which files a check reads, and how one input reaches a check.

A source is a display path and some text, or the reason the text could not be read. The text is not
always on disk: `--content` checks what a write hook is about to write, and a file target is read as the
caller named it. Overrides switch rule ids off per path; matching happens here because it needs the
path the configuration was found from.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

SKIPPED_DIRECTORY_NAMES = {
    ".git",
    ".idea",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    ".vscode",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}


@dataclass(frozen=True)
class Source:
    """One input a check reads: a file's text, or content that has not landed yet."""

    display: str
    text: str | None
    error: str = ""
    ignored: frozenset[str] = frozenset()


def as_display_path(root: Path, path: Path) -> str:
    """The path as the report shows it: relative to the root when it is under it."""
    try:
        return path.relative_to(root).as_posix()

    except ValueError:
        return path.as_posix()


def is_excluded(relative_path: str, patterns: tuple[str, ...]) -> bool:
    """Whether a repository-relative path matches a pattern from `[tool.blusher].exclude`."""
    if not patterns:
        return False

    name = Path(relative_path).name

    return any(
        fnmatch(relative_path, pattern)
        or fnmatch(name, pattern)
        or fnmatch(relative_path, f"{pattern}/**")
        or relative_path.startswith(f"{pattern}/")
        for pattern in patterns
    )


def python_files(root: Path, patterns: tuple[str, ...] = ()) -> list[Path]:
    """Every Python file under the root that is not skipped and not excluded, in a stable order."""
    found: list[Path] = []

    for directory, directory_names, file_names in os.walk(root):
        directory_names[:] = sorted(
            name for name in directory_names if name not in SKIPPED_DIRECTORY_NAMES
        )

        for file_name in sorted(file_names):
            if not file_name.endswith(".py"):
                continue

            path = Path(directory) / file_name
            relative_path = as_display_path(root, path)

            if is_excluded(relative_path, patterns):
                continue

            found.append(path)

    return found


def read_text(path: Path) -> str:
    """A file's text, with its newlines kept exactly as they are on disk."""
    with path.open(encoding="utf-8", newline="") as file:
        return file.read()


def ignored_rules(config: object | None, path: Path) -> frozenset[str]:
    """The rule ids every matching override switches off for one path."""
    if config is None:
        return frozenset()

    overrides = getattr(config, "overrides", ())
    directory = getattr(config, "directory", None)

    if not overrides or directory is None:
        return frozenset()

    try:
        relative_path = path.resolve().relative_to(Path(directory).resolve()).as_posix()

    except (OSError, ValueError):
        return frozenset()

    return frozenset(
        rule
        for override in overrides
        if fnmatch(relative_path, override.path)
        for rule in override.ignore
    )


def load_sources(
    root: Path,
    files: list[Path],
    config: object | None = None,
    display_paths: dict[Path, str] | None = None,
) -> list[Source]:
    """Read every file once, keeping a display path and the ignored rules for each."""
    sources: list[Source] = []

    for path in files:
        display = (display_paths or {}).get(path) or as_display_path(root, path)
        ignored = ignored_rules(config, path)

        try:
            text = read_text(path)

        except (OSError, UnicodeDecodeError) as error:
            sources.append(Source(display, None, str(error), ignored))
            continue

        sources.append(Source(display, text, "", ignored))

    return sources
