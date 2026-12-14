"""The three checks, by name, in the order a report lists them."""

from __future__ import annotations

from blusher.checks.format import run as run_format
from blusher.checks.names import run as run_names
from blusher.checks.style import run as run_style

CHECKS = {
    "format": run_format,
    "style": run_style,
    "names": run_names,
}
