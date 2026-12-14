"""Small builders shared by the tests."""

from __future__ import annotations

from pathlib import Path

CLEAN_MODULE = (
    '"""A module."""\n'
    "\n"
    "\n"
    "def greet(name: str) -> str:\n"
    '    """Greet one person."""\n'
    '    return f"hi {name}"\n'
)
CONFIG = "[tool.blusher]\n"


def write_project(
    folder: Path, files: dict[str, str], config: str = CONFIG
) -> Path:
    """A project folder with a pyproject.toml carrying [tool.blusher] and the named files."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "pyproject.toml").write_text(config, encoding="utf-8")

    for relative_path, text in files.items():
        path = folder / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    return folder
