"""The Stop hook: what the session changed, blocked once, warned while unchanged, capped per session.

The state is one file per (repository, session) under the system temp folder. It holds three things:
the paths the session wrote, the signature of the findings the hook last blocked on, and how many times
it has blocked in this session.

The Stop decision is the signature: a different set of findings blocks, the same set warns. The host's
`stop_hook_active` is deliberately ignored, because another hook blocking a turn says nothing about
whether this set was ever seen; relying on it would let a new finding through whenever some other gate
blocked first. A session cap (five blocks) is the backstop for an agent that keeps editing without
fixing, which would otherwise change the signature with every line shift.

The hook checks the files the session wrote, not the whole repository, unless the project asks for the
repository with `hook-scope = "repository"`. A legacy repository is then not blocked on findings that
were there before anyone touched it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from blusher.checks import CHECKS
from blusher.config import ConfigError, config_file, load_config
from blusher.findings import Finding, sorted_findings
from blusher.sources import (
    Source,
    as_display_path,
    is_excluded,
    load_sources,
    python_files,
)

STATE_DIRECTORY_VARIABLE = "BLUSHER_HOOK_STATE_DIR"
DEFAULT_STATE_DIRECTORY = Path(tempfile.gettempdir()) / "blusher_hook"
MAXIMUM_FINDINGS_SHOWN = 10
MAXIMUM_BLOCKS_WITHOUT_PASS = 5
WRITE_TOOL_NAMES = {"write", "edit", "multiedit"}


def read_event() -> dict[str, Any]:
    """Read the JSON the hook runner sends on stdin; an empty or broken input gives {}."""
    try:
        event = json.load(sys.stdin)

    except (json.JSONDecodeError, OSError):
        return {}

    return event if isinstance(event, dict) else {}


def state_directory() -> Path:
    """Where the per-session files live, never inside the repository."""
    override = os.environ.get(STATE_DIRECTORY_VARIABLE, "").strip()

    return (
        Path(override).expanduser() if override else DEFAULT_STATE_DIRECTORY
    )


def safe_key(text: str) -> str:
    """A string safe to put in a file name."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", text or "unknown")

    return cleaned[:64] or "unknown"


def state_path(root: Path, session_id: str) -> Path:
    """The state file of one repository and one session."""
    repo_key = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16]

    return state_directory() / f"{repo_key}-{safe_key(session_id)}.json"


def read_state(root: Path, session_id: str) -> dict[str, Any]:
    """The stored state, or an empty one when there is none or it cannot be read."""
    try:
        payload = json.loads(state_path(root, session_id).read_text(encoding="utf-8"))

    except (OSError, json.JSONDecodeError):
        return {}

    return payload if isinstance(payload, dict) else {}


def write_state(root: Path, session_id: str, state: dict[str, Any]) -> None:
    """Store the state; a failed write is not fatal."""
    path = state_path(root, session_id)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state), encoding="utf-8")

    except OSError:
        return


def clear_state(root: Path, session_id: str) -> None:
    """Forget everything about this session, so the next failure is new."""
    try:
        state_path(root, session_id).unlink(missing_ok=True)

    except OSError:
        return


def written_file(root: Path, event: dict[str, Any]) -> Path | None:
    """The Python file a write event touched, when it sits under the root."""
    tool_name = str(event.get("tool_name") or "").lower()

    if tool_name not in WRITE_TOOL_NAMES:
        return None

    file_path_text = (event.get("tool_input") or {}).get("file_path")

    if not file_path_text:
        return None

    file_path = Path(str(file_path_text))

    if not file_path.is_absolute():
        file_path = Path(str(event.get("cwd") or root)) / file_path

    try:
        resolved = file_path.resolve()
        resolved.relative_to(root)

    except (OSError, ValueError):
        return None

    if resolved.suffix != ".py" or not resolved.is_file():
        return None

    return resolved


def mark_event(root: Path, event: dict[str, Any], session_id: str) -> None:
    """Record the Python file a write tool touched, for the Stop hook to check."""
    file_path = written_file(root, event)

    if file_path is not None:
        mark_path(root, file_path, session_id)


def mark_path(root: Path, file_path: Path, session_id: str) -> None:
    """Record one resolved path in this session's changed list."""
    relative_path = file_path.relative_to(root).as_posix()
    state = read_state(root, session_id)
    changed = [str(item) for item in state.get("changed") or []]

    if relative_path not in changed:
        changed.append(relative_path)

    state["changed"] = changed
    write_state(root, session_id, state)


def feedback_report(root: Path, file_path: Path, config: object) -> str | None:
    """What the write hook prints for the file it just wrote, or None when it is clean."""
    sources = load_sources(root, [file_path], config)
    findings: list[Finding] = []

    for name in config.checks:
        findings.extend(CHECKS[name](sources, config))

    findings = sorted_findings(findings)

    if not findings:
        return None

    shown = findings[:MAXIMUM_FINDINGS_SHOWN]
    hidden = len(findings) - len(shown)
    relative_path = file_path.relative_to(root).as_posix()
    lines = [f"Blusher found {len(findings)} issue(s) in {relative_path}:", ""]
    lines.extend(finding.render() for finding in shown)

    if hidden > 0:
        lines.append(f"... and {hidden} more")

    lines += ["", "Fix them before continuing; the Stop hook checks the file again."]

    return "\n".join(lines)


def marked_files(root: Path, session_id: str) -> list[Path]:
    """The marked files that still exist, in a stable order."""
    state = read_state(root, session_id)
    files = [root / str(item) for item in state.get("changed") or []]

    return sorted(path for path in files if path.is_file())


def signature_of(findings: list[Finding]) -> str:
    """A stable hash of what was found, so an edit that fixes one finding and adds another is new."""
    digest = "\n".join(finding.key() for finding in sorted_findings(findings))

    return hashlib.sha256(digest.encode("utf-8")).hexdigest()


def report(root: Path, findings: list[Finding], mode: str) -> str:
    """What the model or the user reads: the findings, and what the hook will do next."""
    shown = findings[:MAXIMUM_FINDINGS_SHOWN]
    hidden = len(findings) - len(shown)

    if mode == "same":
        header = f"Blusher still finds the same {len(findings)} issue(s) under {root}; not blocking again."

    elif mode == "cap":
        header = (
            f"Blusher has blocked {MAXIMUM_BLOCKS_WITHOUT_PASS} times since the last clean stop "
            f"and still finds {len(findings)} issue(s) under {root}; not blocking again."
        )

    else:
        header = f"Blusher found {len(findings)} issue(s) under {root}."

    lines = [header, ""]
    lines.extend(finding.render() for finding in shown)

    if hidden > 0:
        lines.append(f"... and {hidden} more")

    lines += [
        "",
        "Fix these, then stop again. Blusher blocks once per distinct set of findings, at most "
        f"{MAXIMUM_BLOCKS_WITHOUT_PASS} times before a clean stop resets the count.",
    ]

    return "\n".join(lines)


def decide(root: Path, session_id: str, findings: list[Finding]) -> dict[str, Any] | None:
    """The decision for one stop: none when clean, a block for a new set, a warning otherwise."""
    if not findings:
        clear_state(root, session_id)

        return None

    state = read_state(root, session_id)
    signature = signature_of(findings)
    blocks = int(state.get("blocks") or 0)

    if state.get("signature") == signature:
        return {"systemMessage": report(root, findings, "same")}

    if blocks >= MAXIMUM_BLOCKS_WITHOUT_PASS:
        return {"systemMessage": report(root, findings, "cap")}

    state.update({"signature": signature, "blocks": blocks + 1, "root": str(root)})
    write_state(root, session_id, state)

    return {"decision": "block", "reason": report(root, findings, "block")}


def checked_sources(root: Path, config: object, session_id: str) -> list[Source]:
    """The sources this stop checks: the marked files, or the whole repository when asked.

    A marked file is a consequence of a write, not a path the caller named, so `exclude` applies to it
    exactly as it does to a folder walk.
    """
    if getattr(config, "hook_scope", "changed") == "repository":
        return load_sources(root, python_files(root, config.exclude), config)

    excluded = tuple(getattr(config, "exclude", ()))
    files = [
        path
        for path in marked_files(root, session_id)
        if not is_excluded(as_display_path(root, path), excluded)
    ]

    return load_sources(root, files, config)


def run_hook(mark: bool = False) -> dict[str, Any] | None:
    """Read the event, run the checks where the project opted in, and return the decision.

    The event's `cwd` is only where discovery starts. The project is the folder whose
    `pyproject.toml` carries the table, and that folder is the root everything else uses: the state
    key, the display paths and the marked files. A stop from a subdirectory is then the same session
    as a stop from the repository root.
    """
    event = read_event()
    start = Path(str(event.get("cwd") or Path.cwd())).expanduser().resolve()
    session_id = str(event.get("session_id") or "")

    if not start.is_dir():
        return None

    try:
        if config_file(start) is None:
            return None

        config = load_config(start)

    except ConfigError as error:
        return {"systemMessage": f"Blusher could not run: {error}"}

    root = (config.directory or start).resolve()

    if mark:
        file_path = written_file(root, event)

        if file_path is None:
            return None

        mark_path(root, file_path, session_id)

        excluded = tuple(getattr(config, "exclude", ()))

        if getattr(config, "post_write_feedback", False) and not is_excluded(
            as_display_path(root, file_path), excluded
        ):
            feedback = feedback_report(root, file_path, config)

            if feedback is not None:
                return {"feedback": feedback}

        return None

    sources = checked_sources(root, config, session_id)
    findings: list[Finding] = []

    for name in config.checks:
        findings.extend(CHECKS[name](sources, config))

    return decide(root, session_id, sorted_findings(findings))
