"""The Stop hook: blocks a new failure once, warns while it is the same, forgets a clean stop."""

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


def call_hook(monkeypatch, event: dict) -> dict | None:
    """Run the hook with this event on stdin and return its decision."""
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))

    return hook.run_hook()


def event_for(folder: Path, stop_hook_active: bool = False) -> dict:
    """The payload a Stop hook receives for a session in this folder."""
    return {
        "hook_event_name": "Stop",
        "cwd": str(folder),
        "session_id": "s1",
        "stop_hook_active": stop_hook_active,
    }


def test_a_project_without_the_table_is_left_alone(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE}, config="[project]\nname = 'x'\n")

    assert call_hook(monkeypatch, event_for(tmp_path)) is None


def test_a_clean_project_says_nothing(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": CLEAN_MODULE})

    assert call_hook(monkeypatch, event_for(tmp_path)) is None


def test_a_finding_blocks_once(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    decision = call_hook(monkeypatch, event_for(tmp_path))

    assert decision is not None
    assert decision["decision"] == "block"
    assert "module.py" in decision["reason"]


def test_the_same_finding_only_warns(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    call_hook(monkeypatch, event_for(tmp_path))
    second = call_hook(monkeypatch, event_for(tmp_path))

    assert second is not None
    assert "decision" not in second
    assert "systemMessage" in second


def test_a_changed_finding_blocks_again(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    call_hook(monkeypatch, event_for(tmp_path))
    write_project(tmp_path, {"other.py": "print(2)\n"})
    second = call_hook(monkeypatch, event_for(tmp_path))

    assert second is not None
    assert second["decision"] == "block"


def test_a_clean_stop_forgets_the_failure(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    call_hook(monkeypatch, event_for(tmp_path))
    write_project(tmp_path, {"module.py": CLEAN_MODULE})

    assert call_hook(monkeypatch, event_for(tmp_path)) is None

    write_project(tmp_path, {"module.py": BAD_MODULE})

    assert call_hook(monkeypatch, event_for(tmp_path))["decision"] == "block"


def test_a_second_stop_in_the_same_turn_only_warns(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    decision = call_hook(monkeypatch, event_for(tmp_path, stop_hook_active=True))

    assert decision is not None
    assert "decision" not in decision


def test_a_broken_table_warns_instead_of_blocking(tmp_path: Path, monkeypatch) -> None:
    write_project(
        tmp_path, {"module.py": CLEAN_MODULE}, config="[tool.blusher]\nnope = 1\n"
    )
    decision = call_hook(monkeypatch, event_for(tmp_path))

    assert decision is not None
    assert "could not run" in decision["systemMessage"]


def test_the_hook_exits_zero_either_way(tmp_path: Path, monkeypatch) -> None:
    write_project(tmp_path, {"module.py": BAD_MODULE})
    monkeypatch.setattr(
        "sys.stdin", io.StringIO(json.dumps(event_for(tmp_path)))
    )

    assert main(["hook"]) == 0
