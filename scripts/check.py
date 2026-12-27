"""The hook the plugin registers: run `blusher hook` from the installed package.

The plugin carries the wiring; the checks are the `blusher` package. Without it, this script says so in
a `systemMessage` and exits 0, because a missing install is not a finding and must never block a turn.
"""

from __future__ import annotations

import json
import sys

INSTALL_HINT = 'pip install "blusher @ git+https://github.com/StarsExpress/Blusher@v1.1.0"'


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

    return blusher_main(["hook", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
