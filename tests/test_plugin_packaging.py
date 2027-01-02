"""The plugin and the DSH bundle: manifests that load, hooks that point at real files, one version."""

from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import blusher

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / ".claude-plugin" / "plugin.json"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
HOOKS = ROOT / "hooks" / "hooks.json"
ICON = ROOT / ".claude-plugin" / "icon.png"
DSH = ROOT / "dsh"
PLUGIN_ROOT = "${CLAUDE_PLUGIN_ROOT}/"


def load(path: Path) -> dict:
    """One JSON file of the plugin or the bundle."""
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_manifest_names_the_package_version() -> None:
    manifest = load(MANIFEST)

    assert manifest["name"] == "blusher"
    assert manifest["version"] == blusher.__version__


def test_the_manifest_name_is_kebab_case() -> None:
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", load(MANIFEST)["name"])


def test_every_hook_argument_points_at_a_file_that_exists() -> None:
    missing = []

    for groups in load(HOOKS)["hooks"].values():
        for group in groups:
            for hook in group["hooks"]:
                for argument in [*hook.get("args", []), hook.get("command", "")]:
                    if PLUGIN_ROOT not in argument:
                        continue

                    path = ROOT / argument.split(PLUGIN_ROOT, 1)[1]

                    if not path.is_file():
                        missing.append(argument)

    assert not missing, "hooks point at files that do not exist:\n  " + "\n  ".join(
        missing
    )


def test_the_stop_hook_and_the_mark_are_registered() -> None:
    hooks = load(HOOKS)["hooks"]

    assert set(hooks) == {"PostToolUse", "Stop"}

    post_tool = hooks["PostToolUse"][0]["hooks"][0]

    assert "--mark" in post_tool["args"]


def test_the_dsh_bundle_registers_the_mark_too() -> None:
    hooks = load(DSH / "hooks.json")["hooks"]

    assert set(hooks) == {"PostToolUse", "Stop"}

    post_tool = hooks["PostToolUse"][0]["hooks"][0]

    assert post_tool["command"] == "python3 -m blusher hook --mark"


def test_the_marketplace_lists_this_plugin() -> None:
    entry = load(MARKETPLACE)["plugins"][0]

    assert entry["name"] == load(MANIFEST)["name"]
    assert entry["source"] == "./"


def test_the_readme_version_badge_matches_the_package() -> None:
    badge = f"version-{blusher.__version__}-blue"

    assert badge in (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_icon_meets_the_directory_limits() -> None:
    data = ICON.read_bytes()

    assert data.startswith(b"\x89PNG\r\n\x1a\n")

    width, height = struct.unpack(">II", data[16:24])

    assert width == height
    assert 512 <= width <= 2048
    assert len(data) < 2_000_000


def test_the_dsh_bundle_runs_the_hook() -> None:
    command = load(DSH / "hooks.json")["hooks"]["Stop"][0]["hooks"][0]["command"]

    assert command == "python3 -m blusher hook"


def test_the_dsh_bundle_version_matches_the_package() -> None:
    assert load(DSH / "package.json")["version"] == blusher.__version__


def test_the_dsh_bundle_ships_every_file_it_names() -> None:
    manifest = load(DSH / "package.json")

    for name in manifest["files"]:
        assert (DSH / name).exists(), f"dsh/{name} is listed but missing"


def test_the_dsh_patch_can_be_installed_from_git() -> None:
    """The bundle is installed from a tag, so its patch may not carry a path from this machine."""
    manifest = load(DSH / "package.json")
    patch = (DSH / "cordis.patch.yml").read_text(encoding="utf-8")

    assert manifest["name"] in patch, "the patch must insert the package by its own name"
    assert "/Users/" not in patch, "an absolute path would break a git install"
    assert (DSH / "lib" / "index.js").is_file(), "the bundle entry point is missing"


def test_the_check_wrapper_ignores_a_foreign_flag() -> None:
    """The contour gate calls this script with `--fast`; a flag not ours must not kill the hook."""
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check.py"), "--fast"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "unrecognized arguments" not in completed.stderr
