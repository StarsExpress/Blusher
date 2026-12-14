"""The Stop hook: block once per distinct failure, warn while it is unchanged, and stay quiet when clean.

The state is one file per repository under the system temp folder, holding the signature of the last
findings the hook blocked on. A stop with a different signature blocks again; the same signature only
warns, so a check a session cannot satisfy cannot force a turn forever. A clean stop removes the file,
so the next failure is new.

The hook runs only where the project opted in with a `[tool.blusher]` table: a plugin installed for
every project must not lint a repository that never asked for it.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from blusher.checks import CHECKS
from blusher.config import ConfigError, config_file, load_config
from blusher.findings import Finding, sorted_findings
from blusher.sources import load_sources, python_files

STATE_DIRECTORY_VARIABLE = "BLUSHER_HOOK_STATE_DIR"
DEFAULT_STATE_DIRECTORY = Path(tempfile.gettempdir()) / "blusher_hook"
MAXIMUM_FINDINGS_SHOWN = 10


def read_event() -> dict[str, Any]:
    """Read the JSON the hook runner sends on stdin; an empty or broken input gives {}."""
    try:
        event = json.load(sys.stdin)

    except (json.JSONDecodeError, OSError):
        return {}

    return event if isinstance(event, dict) else {}


def state_directory() -> Path:
    """Where the per-repository signatures live, never inside the repository."""
    override = os.environ.get(STATE_DIRECTORY_VARIABLE, "").strip()

    return (
        Path(override).expanduser() if override else DEFAULT_STATE_DIRECTORY
    )


def state_path(root: Path) -> Path:
    """The signature file of one repository, named by the hash of its absolute path."""
    key = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16]

    return state_directory() / f"{key}.json"


def read_signature(root: Path) -> str | None:
    """The signature the last blocking stop stored, or None when there is none or it is unreadable."""
    try:
        payload = json.loads(state_path(root).read_text(encoding="utf-8"))

    except (OSError, json.JSONDecodeError):
        return None

    signature = payload.get("signature") if isinstance(payload, dict) else None

    return signature if isinstance(signature, str) else None


def write_signature(root: Path, signature: str) -> None:
    """Store the signature of the findings a stop blocked on; a failed write is not fatal."""
    path = state_path(root)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"root": str(root), "signature": signature}),
            encoding="utf-8",
        )

    except OSError:
        return


def clear_signature(root: Path) -> None:
    """Forget the last failure, so the next one blocks as new."""
    try:
        state_path(root).unlink(missing_ok=True)

    except OSError:
        return


def signature_of(findings: list[Finding]) -> str:
    """A stable hash of what was found, so an edit that fixes one finding and adds another is new."""
    digest = "\n".join(finding.key() for finding in sorted_findings(findings))

    return hashlib.sha256(digest.encode("utf-8")).hexdigest()


def report(root: Path, findings: list[Finding], warning: bool) -> str:
    """What the model or the user reads: the findings, and what the hook will do next."""
    shown = findings[:MAXIMUM_FINDINGS_SHOWN]
    hidden = len(findings) - len(shown)

    if warning:
        header = f"Blusher still finds {len(findings)} issue(s) under {root}; not blocking again."

    else:
        header = f"Blusher found {len(findings)} issue(s) under {root}."

    lines = [header, ""]
    lines.extend(finding.render() for finding in shown)

    if hidden > 0:
        lines.append(f"... and {hidden} more")

    lines += [
        "",
        "Fix these, then stop again. Blusher blocks once per distinct failure; a later stop "
        "with the same findings only warns.",
    ]

    return "\n".join(lines)


def decide(root: Path, findings: list[Finding], stop_hook_active: bool) -> dict[str, Any] | None:
    """The decision for one stop: none when clean, a block for a new failure, a warning for the same one."""
    if not findings:
        clear_signature(root)

        return None

    signature = signature_of(findings)

    if stop_hook_active or read_signature(root) == signature:
        return {"systemMessage": report(root, findings, warning=True)}

    write_signature(root, signature)

    return {"decision": "block", "reason": report(root, findings, warning=False)}


def run_hook() -> dict[str, Any] | None:
    """Read the event, run the checks where the project opted in, and return the decision."""
    event = read_event()
    root = Path(str(event.get("cwd") or Path.cwd())).expanduser().resolve()

    if not root.is_dir() or config_file(root) is None:
        return None

    try:
        config = load_config(root)

    except ConfigError as error:
        return {"systemMessage": f"Blusher could not run: {error}"}

    findings: list[Finding] = []
    sources = load_sources(root, python_files(root, config.exclude), config)

    for name in config.checks:
        findings.extend(CHECKS[name](sources, config))

    return decide(root, sorted_findings(findings), bool(event.get("stop_hook_active")))
