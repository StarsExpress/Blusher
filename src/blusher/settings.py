"""Constants shared by the package, so no module has to import another just for a default."""

from __future__ import annotations

CHECK_NAMES = ("format", "style", "names")

# The rule ids are a configuration contract: an override names them, so they outlive a message
# rewrite and are documented in the README.
RULE_IDS = {
    "format": (
        "trailing-whitespace",
        "tab-indentation",
        "crlf-line-ending",
        "blank-line-run",
        "final-newline",
    ),
    "style": (
        "module-docstring",
        "type-hints",
        "blank-before-branch",
        "line-length",
        "comment-period",
        "docstring-period",
        "constants-above-functions",
        "statement-wall",
    ),
    "names": (
        "snake-case",
        "cap-words",
        "abbreviation",
        "builtin-shadow",
    ),
}

# Findings about the file rather than about the code; they have ids so an override can reach them.
DIAGNOSTIC_RULE_IDS = ("unreadable", "syntax")

KNOWN_RULE_IDS = frozenset(
    [rule for rules in RULE_IDS.values() for rule in rules] + list(DIAGNOSTIC_RULE_IDS)
)

DEFAULT_LINE_LENGTH = 100
MINIMUM_LINE_LENGTH = 20
