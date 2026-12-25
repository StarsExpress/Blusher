"""Check the action pins a diff adds against the tags their comments name.

Dev-only tool: the code-review workflow runs it to write `facts.txt` before the reviewer reads the
diff, and the shipped package does not carry it. It reads the diff for the refs the pull request adds
and the file each one sits in, so a `uses:` key is told apart from the same text inside a block
scalar, in a Markdown example, or in a `reuses:` value.

Usage (from the repository root):
    python -m tools.pin_check --diff pr.raw
    python -m tools.pin_check --diff pr.raw --root .
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

HEADER_PREFIX = "diff --git "
HUNK_PREFIX = "@@ "
TAG_PREFIX = "refs/tags/"
WORKFLOW_SUFFIXES = (".yml", ".yaml")

HUNK_PATTERN = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
REFERENCE_PATTERN = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
MOVING_PATTERN = re.compile(r"^v[0-9]+$")
VERSION_PATTERN = re.compile(r"^v?[0-9][0-9A-Za-z._+-]*$")
KEY_PATTERN = re.compile(r"""^(?:"uses"|'uses'|uses)\s*:\s*(.*)$""")
FLOW_KEY_PATTERN = re.compile(r"""(?:^\{|,|\s)(?:"uses"|'uses'|uses)\s*:\s*""")
COMMENT_PATTERN = re.compile(r"#\s*(.+)$")
BLOCK_PATTERN = re.compile(r"[|>][+-]?\s*(?:#.*)?$")

TagLookup = Callable[[str], dict[str, str] | None]


@dataclass(frozen=True)
class Pin:
    """One `uses:` value an added line sets, with the tag its trailing comment names."""

    value: str
    tag: str


def scalar(text: str, flow: bool) -> tuple[str, str]:
    """The value a `uses:` key starts with, and the text that follows it."""
    text = text.lstrip()
    quote = text[:1]

    if quote in ("'", '"'):
        end = text.find(quote, 1)

        return (text[1:end], text[end + 1:]) if end >= 0 else ("", "")

    stops = " \t,}" if flow else " \t"
    cut = len(text)

    for index, character in enumerate(text):
        if character in stops:
            cut = index
            break

    return text[:cut], text[cut:]


def tag_of(comment: str) -> str:
    """The tag a trailing comment names: its last version-shaped word, else its first."""
    words = comment.split()

    if not words:
        return ""

    for word in reversed(words):
        candidate = word.rsplit("@", 1)[-1]

        if VERSION_PATTERN.match(candidate):
            return candidate

    return words[0]


def pin_of(line: str) -> Pin | None:
    """The pin a YAML line sets as `uses`, or None when the line sets none."""
    text = line.strip()

    if text.startswith("-"):
        text = text[1:].lstrip()

    if text.startswith("{"):
        found = FLOW_KEY_PATTERN.search(text)

        if found is None:
            return None

        value, after = scalar(text[found.end():], flow=True)

    else:
        found = KEY_PATTERN.match(text)

        if found is None:
            return None

        value, after = scalar(found.group(1), flow=False)

    if not value:
        return None

    comment = COMMENT_PATTERN.search(after)

    return Pin(value, tag_of(comment.group(1)) if comment else "")


def header_path(line: str) -> str | None:
    """The new-side path of a `diff --git` header, with git's quoting removed."""
    rest = line[len(HEADER_PREFIX):]
    separator = '" "b/' if rest.startswith('"') else " b/"
    pieces = rest.rsplit(separator, 1)

    if len(pieces) != 2:
        return None

    return pieces[1].rstrip('"')


def added_lines(text: str) -> dict[str, set[int]]:
    """The new-file line numbers each file's diff adds, keyed by the new path."""
    groups: dict[str, set[int]] = {}
    path: str | None = None
    number = 0

    for line in text.splitlines():
        if line.startswith(HEADER_PREFIX):
            path = header_path(line)
            number = 0
            continue

        if path is None:
            continue

        if line.startswith(HUNK_PREFIX):
            found = HUNK_PATTERN.match(line)
            number = int(found.group(1)) if found else 0
            continue

        if number == 0:
            continue

        if line.startswith("+"):
            groups.setdefault(path, set()).add(number)
            number += 1

        elif line.startswith(("-", "\\")):
            continue

        else:
            number += 1

    return groups


def block_lines(lines: list[str]) -> set[int]:
    """The 1-based numbers of the lines that sit inside a YAML block scalar."""
    inside: set[int] = set()
    indent = -1

    for number, line in enumerate(lines, 1):
        if indent >= 0:
            stripped = line.strip()

            if not stripped:
                inside.add(number)
                continue

            column = len(line) - len(line.lstrip(" "))

            if column > indent:
                inside.add(number)
                continue

            indent = -1

        text = line.rstrip()

        if not text.lstrip().startswith("#") and BLOCK_PATTERN.search(text):
            indent = len(line) - len(line.lstrip(" "))

    return inside


def workspace_lines(root: Path, path: str) -> list[str] | None:
    """The lines of a file in the workspace, or None when it cannot be read."""
    if path.startswith("/") or ".." in Path(path).parts:
        return None

    try:
        return Path(root, path).read_text(encoding="utf-8", errors="replace").splitlines()

    except OSError:
        return None


def fact_of(pin: Pin, lookup: TagLookup) -> str:
    """One facts line: verified, a mismatch, or the reason the pin was not checked."""
    value = pin.value

    if value.startswith("./"):
        return f"local action: {value}"

    if "@" not in value:
        return f"not checked: {value}, not a repository name"

    reference, _, digest = value.partition("@")

    if not REFERENCE_PATTERN.match(reference):
        return f"not checked: {value}, not a repository name"

    if not COMMIT_PATTERN.match(digest):
        return f"not pinned to a commit: {value}"

    if not pin.tag:
        return f"no tag named: {reference}@{digest[:7]} has no tag in its comment"

    tags = lookup("/".join(reference.split("/")[:2]))

    if tags is None:
        return f"not checked: {reference}, the tag list could not be fetched"

    target = tags.get(f"{pin.tag}^{{}}", tags.get(pin.tag))

    if target is None:
        return f"mismatch: {reference}@{digest[:7]}, but the repository has no tag {pin.tag}"

    if target != digest:
        return f"mismatch: {reference}@{digest[:7]}, but tag {pin.tag} is {target[:7]}"

    if MOVING_PATTERN.match(pin.tag):
        return f"verified: {reference}@{digest[:7]} is the commit of tag {pin.tag}, which is a moving tag"

    return f"verified: {reference}@{digest[:7]} is the commit of tag {pin.tag}"


def facts_for_file(path: str, numbers: set[int], root: Path, lookup: TagLookup) -> list[str]:
    """The facts lines for the pins one file's added lines set."""
    lines = workspace_lines(root, path)

    if lines is None:
        return [f"not checked: {path}, the file could not be read"]

    inside = block_lines(lines)
    facts: list[str] = []

    for number in sorted(numbers):
        if number in inside:
            continue

        if number > len(lines):
            facts.append(f"not checked: {path}, the diff names line {number} and the file has none")
            continue

        pin = pin_of(lines[number - 1])

        if pin is not None:
            facts.append(fact_of(pin, lookup))

    return facts


def facts_for_diff(groups: dict[str, set[int]], root: Path, lookup: TagLookup) -> list[str]:
    """Every facts line for a diff, one per pinned action, or the line that says there is none."""
    cache: dict[str, dict[str, str] | None] = {}

    def lookup_once(repository: str) -> dict[str, str] | None:
        """The tag list of a repository, fetched at most once."""
        if repository not in cache:
            cache[repository] = lookup(repository)

        return cache[repository]

    facts: list[str] = []

    for path in sorted(groups):
        if path.endswith(WORKFLOW_SUFFIXES):
            facts.extend(facts_for_file(path, groups[path], root, lookup_once))

    return list(dict.fromkeys(facts)) or ["no pinned actions in this diff"]


def lookup_tags(repository: str) -> dict[str, str] | None:
    """Every tag a repository has, or None when the listing cannot be fetched."""
    command = ["git", "ls-remote", "--tags", f"https://github.com/{repository}"]

    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)

    except (OSError, subprocess.SubprocessError):
        return None

    if result.returncode != 0:
        return None

    tags: dict[str, str] = {}

    for row in result.stdout.splitlines():
        commit, _, name = row.partition("\t")

        if name.startswith(TAG_PREFIX):
            tags.setdefault(name[len(TAG_PREFIX):], commit)

    return tags


def parse_args(argv: list[str]) -> argparse.Namespace:
    """The command line: the diff to read and the workspace it belongs to."""
    parser = argparse.ArgumentParser(description="Check the action pins a diff adds.")
    parser.add_argument("--diff", default="pr.raw", help="the unified diff to read")
    parser.add_argument("--root", default=".", help="the workspace the diff belongs to")

    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    """Print the facts file; 0 when it ran, 2 when the diff itself could not be read."""
    options = parse_args(argv)
    diff = Path(options.diff)

    try:
        text = diff.read_text(encoding="utf-8", errors="replace")

    except OSError:
        print(f"the diff could not be read: {diff}", file=sys.stderr)
        return 2

    for line in facts_for_diff(added_lines(text), Path(options.root), lookup_tags):
        print(line)

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
