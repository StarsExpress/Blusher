"""Which files a check reads, and how one is loaded.

A check sees Python files only: the three checks read the same syntax tree, and a file that is not
Python has no tree to read. Virtual environments, caches and build output are never walked.
"""

from __future__ import annotations

import os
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


def as_display_path(root: Path, path: Path) -> str:
    """The path as the report shows it: relative to the root when it is under it."""
    try:
        return path.relative_to(root).as_posix()

    except ValueError:
        return path.as_posix()


def read_text(path: Path) -> str:
    """A file's text, with its newlines kept exactly as they are on disk."""
    with path.open(encoding="utf-8", newline="") as file:
        return file.read()
