"""The Stop hook: marks, scope, the block-once rule, the session cap and the clean stop."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from blusher import hook
from blusher.cli import main
from helpers import CLEAN_MODULE, write_project

BAD_MODULE = "print(1)\n"


@pytest.fixture(autouse=True)
def state_folder(tmp_path: Path, monkeypatch) -> Path:
    """Keep every test's hook state in its own temporary folder."""
    folder = tmp_path / "state"
    monkeypatch.setenv("BLUSHER_HOOK_STATE_DIR", str(folder))

    return folder


def feed(monkeypatch, event: dict) -> None:
    """Put this event on stdin."""
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))


def mark(monkeypatch, folder: Path, *names: str) -> None:
    """Record these files the way a write tool event would."""
    for name in names:
        feed(
            monkeypatch,
            {
                "hook_event_name": "PostToolUse",
                "cwd": str(folder),
                "session_id": "s1",
                "tool_name": "Write",
                "tool_input": {"file_path": str(folder / name)},
            },
        )

        assert hook.run_hook(mark=True) is None


def call_hook(
    monkeypatch,
    folder: Path,
    stop_hook_active: bool = False,
    cwd: Path | None = None,
) -> dict | None:
    """Run the Stop hook for a session whose event says it stopped in `cwd`."""
    feed(
        monkeypatch,
        {
            "hook_event_name": "Stop",
            "cwd": str(cwd or folder),
            "session_id": "s1",
            "stop_hook_active": stop_hook_active,
        },
    )

    return hook.run_hook()


def test_a_project_without_the_table_is_left_alone(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE}, config="[project]\nname = 'x'\n")

    assert call_hook(monkeypatch, tmp_path) is None


def test_without_a_mark_nothing_is_checked(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})

    assert call_hook(monkeypatch, tmp_path) is None


def test_only_marked_files_are_checked(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"clean.py": CLEAN_MODULE, "old.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "clean.py")

    assert call_hook(monkeypatch, tmp_path) is None


def test_a_marked_finding_blocks_once(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    decision = call_hook(monkeypatch, tmp_path)

    assert decision is not None
    assert decision["decision"] == "block"
    assert "module.py" in decision["reason"]


def test_the_same_finding_only_warns(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    call_hook(monkeypatch, tmp_path)
    second = call_hook(monkeypatch, tmp_path)

    assert second is not None
    assert "decision" not in second
    assert "systemMessage" in second


def test_a_changed_finding_blocks_again(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    call_hook(monkeypatch, tmp_path)
    write_project(tmp_path, {"other.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "other.py")
    second = call_hook(monkeypatch, tmp_path)

    assert second is not None
    assert second["decision"] == "block"


def test_a_new_finding_blocks_even_when_another_hook_blocked(
    tmp_path: Path, monkeypatch
) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    decision = call_hook(monkeypatch, tmp_path, stop_hook_active=True)

    assert decision is not None
    assert decision["decision"] == "block"


def test_a_clean_stop_forgets_the_failure(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    call_hook(monkeypatch, tmp_path)
    write_project(tmp_path, {"module.py": CLEAN_MODULE})
    mark(monkeypatch, tmp_path, "module.py")

    assert call_hook(monkeypatch, tmp_path) is None

    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")

    assert call_hook(monkeypatch, tmp_path)["decision"] == "block"


def test_the_session_cap_stops_the_sixth_block(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {f"bad{index}.py": BAD_MODULE for index in range(1, 7)})

    for index in range(1, 6):
        mark(monkeypatch, tmp_path, f"bad{index}.py")
        assert call_hook(monkeypatch, tmp_path)["decision"] == "block"

    mark(monkeypatch, tmp_path, "bad6.py")
    sixth = call_hook(monkeypatch, tmp_path)

    assert sixth is not None
    assert "decision" not in sixth
    assert "blocked 5 times since the last clean stop" in sixth["systemMessage"]


def test_repository_scope_checks_the_whole_tree(tmp_path: Path, monkeypatch) -> None:
    config = '[tool.blusher]\nhook-scope = "repository"\n'
    write_project(tmp_path, {"old.py": BAD_MODULE}, config=config)
    decision = call_hook(monkeypatch, tmp_path)

    assert decision is not None
    assert decision["decision"] == "block"


def test_a_mark_for_a_non_python_file_is_ignored(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"notes.txt": "hello\n"})
    mark(monkeypatch, tmp_path, "notes.txt")

    assert call_hook(monkeypatch, tmp_path) is None


def test_a_mark_outside_the_repository_is_ignored(tmp_path: Path, monkeypatch) -> None:
    project = write_project(tmp_path / "project", {"module.py": CLEAN_MODULE})
    outside = tmp_path / "outside.py"
    outside.write_text(BAD_MODULE, encoding="utf-8")
    feed(
        monkeypatch,
        {
            "hook_event_name": "PostToolUse",
            "cwd": str(project),
            "session_id": "s1",
            "tool_name": "Write",
            "tool_input": {"file_path": str(outside)},
        },
    )
    assert hook.run_hook(mark=True) is None
    assert call_hook(monkeypatch, project) is None


def test_a_broken_table_warns_instead_of_blocking(tmp_path: Path, monkeypatch) -> None:
    write_project(
        tmp_path, {"module.py": CLEAN_MODULE}, config="[tool.blusher]\nnope = 1\n"
    )
    decision = call_hook(monkeypatch, tmp_path)

    assert decision is not None
    assert "could not run" in decision["systemMessage"]


def test_the_hook_exits_zero_either_way(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    feed(
        monkeypatch,
        {
            "hook_event_name": "Stop",
            "cwd": str(tmp_path),
            "session_id": "s1",
        },
    )

    assert main(["hook"]) == 0


def test_an_excluded_marked_file_is_not_checked(tmp_path: Path, monkeypatch) -> None:
    config = '[tool.blusher]\nexclude = ["migrations"]\n'
    project = write_project(
        tmp_path, {"migrations/m.py": BAD_MODULE}, config=config
    )
    mark(monkeypatch, project, "migrations/m.py")

    assert call_hook(monkeypatch, project) is None


def test_a_stop_from_a_subdirectory_uses_the_project_root(
    tmp_path: Path, monkeypatch
) -> None:
    write_project(tmp_path, {"app.py": BAD_MODULE})
    (tmp_path / "src").mkdir()
    mark(monkeypatch, tmp_path, "app.py")
    decision = call_hook(monkeypatch, tmp_path, cwd=tmp_path / "src")

    assert decision is not None
    assert decision["decision"] == "block"
    assert "app.py:1:1:" in decision["reason"]


def test_the_cap_resets_after_a_clean_stop(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    assert call_hook(monkeypatch, tmp_path)["decision"] == "block"

    write_project(tmp_path, {"module.py": CLEAN_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    assert call_hook(monkeypatch, tmp_path) is None

    write_project(tmp_path, {"module.py": BAD_MODULE})
    mark(monkeypatch, tmp_path, "module.py")
    assert call_hook(monkeypatch, tmp_path)["decision"] == "block"


def mark_for_feedback(monkeypatch, folder: Path, name: str) -> dict | None:
    """Run the write hook for one file and return its payload."""
    feed(
        monkeypatch,
        {
            "hook_event_name": "PostToolUse",
            "cwd": str(folder),
            "session_id": "s1",
            "tool_name": "Write",
            "tool_input": {"file_path": str(folder / name)},
        },
    )

    return hook.run_hook(mark=True)


def test_write_feedback_is_off_by_default(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})

    assert mark_for_feedback(monkeypatch, tmp_path, "module.py") is None


def test_write_feedback_reports_the_file_just_written(
    tmp_path: Path, monkeypatch
) -> None:
    write_project(
        tmp_path,
        {"module.py": BAD_MODULE},
        config='[tool.blusher]\npost-write-feedback = true\n',
    )
    payload = mark_for_feedback(monkeypatch, tmp_path, "module.py")

    assert payload is not None
    assert "module.py" in payload["feedback"]
    assert "[style:module-docstring]" in payload["feedback"]


def test_write_feedback_is_silent_for_a_clean_file(tmp_path: Path, monkeypatch) -> None:
    write_project(
        tmp_path,
        {"module.py": CLEAN_MODULE},
        config='[tool.blusher]\npost-write-feedback = true\n',
    )

    assert mark_for_feedback(monkeypatch, tmp_path, "module.py") is None


def test_write_feedback_honors_exclude(tmp_path: Path, monkeypatch) -> None:
    config = '[tool.blusher]\npost-write-feedback = true\nexclude = ["migrations"]\n'
    write_project(tmp_path, {"migrations/m.py": BAD_MODULE}, config=config)

    assert mark_for_feedback(monkeypatch, tmp_path, "migrations/m.py") is None


def test_write_feedback_honors_overrides(tmp_path: Path, monkeypatch) -> None:
    config = (
        "[tool.blusher]\npost-write-feedback = true\n"
        "[[tool.blusher.overrides]]\n"
        'path = "tests/**"\n'
        'ignore = ["type-hints", "abbreviation"]\n'
    )
    write_project(
        tmp_path,
        {"tests/test_x.py": '"""A test."""\n\n\ndef test_x(tmp_path):\n    assert tmp_path\n'},
        config=config,
    )

    assert mark_for_feedback(monkeypatch, tmp_path, "tests/test_x.py") is None


def test_write_feedback_honors_the_check_selection(
    tmp_path: Path, monkeypatch
) -> None:
    config = '[tool.blusher]\npost-write-feedback = true\nchecks = ["names"]\n'
    write_project(tmp_path, {"module.py": BAD_MODULE}, config=config)

    assert mark_for_feedback(monkeypatch, tmp_path, "module.py") is None


def test_write_feedback_ignores_a_non_python_file(
    tmp_path: Path, monkeypatch
) -> None:
    write_project(
        tmp_path,
        {"notes.txt": "hello\n"},
        config='[tool.blusher]\npost-write-feedback = true\n',
    )

    assert mark_for_feedback(monkeypatch, tmp_path, "notes.txt") is None


def test_write_feedback_still_marks_the_file_for_the_stop_hook(
    tmp_path: Path, monkeypatch
) -> None:
    write_project(
        tmp_path,
        {"module.py": BAD_MODULE},
        config='[tool.blusher]\npost-write-feedback = true\n',
    )
    mark_for_feedback(monkeypatch, tmp_path, "module.py")
    decision = call_hook(monkeypatch, tmp_path)

    assert decision is not None
    assert decision["decision"] == "block"


def test_broken_toml_warns_instead_of_crashing(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": CLEAN_MODULE}, config="[tool.blusher\n")
    decision = call_hook(monkeypatch, tmp_path)

    assert decision is not None
    assert "could not run" in decision["systemMessage"]
