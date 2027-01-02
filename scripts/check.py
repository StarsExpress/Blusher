"""The hook the plugin registers: run `blusher hook` from the installed package.

The plugin carries the wiring; the checks are the `blusher` package. Without it, this script says so in
a `systemMessage` and exits 0, because a missing install is not a finding and must never block a turn.

The contour gate's profile-wide hook also calls this script, with `--fast` for its mid-turn subset.
This repository's own gate is `python3 -m tools.check_code_style && python3 -m pytest -q`, so both
modes of the wrapper ignore extra arguments and run the same hook: a flag meant for another
repository's check script is not a Blusher finding.
"""

from __future__ import annotations

import json
import sys

INSTALL_HINT = 'pip install "blusher @ git+https://github.com/StarsExpress/Blusher@v1.1.1"'


def missing_message() -> str:
    """What the user sees when the hook ran a Python that cannot import the package."""
    return (
        "Blusher is registered as a plugin, but the `blusher` package is not importable by the "
        f"interpreter that ran this hook ({sys.executable}), so no check ran. Install it for that "
        f"interpreter ({INSTALL_HINT}), or point the hook at your venv's Python by editing "
        "the hook configuration."
    )


def main() -> int:
    """Forward the hook payload to the package's hook command."""
    try:
        from blusher.cli import main as blusher_main

    except ModuleNotFoundError:
        print(json.dumps({"systemMessage": missing_message()}))

        return 0

    # The wrapper's own flag is `--mark`; anything else is the caller's, and a foreign flag (the
    # contour gate's `--fast`) must not kill the run, so only the wrapper's is forwarded.
    hook_arguments = ["hook"]

    if "--mark" in sys.argv[1:]:
        hook_arguments.append("--mark")

    return blusher_main(hook_arguments)


if __name__ == "__main__":
    sys.exit(main())
