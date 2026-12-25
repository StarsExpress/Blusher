"""Check the action pins a diff adds against the tags their comments name.

Dev-only tool: the code-review workflow runs it to write `facts.txt` before the reviewer reads the
diff, and the shipped package does not carry it. It reads the pinned line out of the file the diff
names rather than out of the diff's text, so the same words inside a block scalar or a Markdown
example are not a pin. It is a line reader that tracks quotes and block scalars, not a YAML parser.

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
WORKFLOW_DIRECTORY = ".github/workflows/"
WORKFLOW_SUFFIXES = (".yml", ".yaml")
ACTION_FILES = ("action.yml", "action.yaml")
KEY_DELIMITERS = "{[,:-'\""

HUNK_PATTERN = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
REFERENCE_PATTERN = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
MOVING_PATTERN = re.compile(r"^v[0-9]+$")
VERSION_PATTERN = re.compile(r"^(?:v[0-9][0-9A-Za-z._+-]*|[0-9]+\.[0-9][0-9A-Za-z._+-]*)$")
KEY_PATTERN = re.compile(r"""(?<![A-Za-z0-9_.-])(?:"uses"|'uses'|uses)\s*:""")
COMMENT_PATTERN = re.compile(r"#\s*(.+)$")
BLOCK_PATTERN = re.compile(r":\s*[|>][+-]?[0-9]*\s*$")

TagLookup = Callable[[str], dict[str, str] | None]


@dataclass(frozen=True)
class Pin:
    """One `uses:` value an added line sets, with the tag its trailing comment names."""

    value: str
    tag: str


def opens_quote(line: str, index: int) -> bool:
    """Whether the quote at `index` starts a scalar, rather than sitting inside a plain word."""
    before = line[:index].rstrip()

    return not before or before[-1] in KEY_DELIMITERS


def mask_quotes(line: str) -> str:
    """The line with every quoted value blanked, so a key inside one is not read as a key."""
    masked = list(line)
    index = 0

    while index < len(line):
        quote = line[index]

        if quote not in ("'", '"') or not opens_quote(line, index):
            index += 1
            continue

        end = line.find(quote, index + 1)

        if end < 0:
            break

        if not line[end + 1:].lstrip().startswith(":"):
            for position in range(index + 1, end):
                masked[position] = " "

        index = end + 1

    return "".join(masked)


def strip_comment(line: str) -> str:
    """A line up to its comment, which starts at a `#` that follows a space or starts the line."""
    index = 0

    while index < len(line):
        character = line[index]

        if character in ("'", '"') and opens_quote(line, index):
            end = line.find(character, index + 1)

            if end < 0:
                return line

            index = end + 1
            continue

        if character == "#" and (index == 0 or line[index - 1] in " \t"):
            return line[:index]

        index += 1

    return line


def indent_of(line: str) -> int:
    """The column the key of a line starts at, past the indentation and any sequence dash."""
    stripped = line.lstrip(" ")
    column = len(line) - len(stripped)

    if stripped.startswith("-"):
        rest = stripped[1:]
        column += 1 + len(rest) - len(rest.lstrip(" "))
        stripped = rest.lstrip(" ")

    return column


def scalar(text: str) -> tuple[str, str]:
    """The value a `uses:` key starts with, and the text that follows it."""
    text = text.lstrip()
    quote = text[:1]

    if quote in ("'", '"'):
        end = text.find(quote, 1)

        return (text[1:end], text[end + 1:]) if end >= 0 else ("", "")

    cut = len(text)

    for index, character in enumerate(text):
        if character in " \t,}]":
            cut = index
            break

    return text[:cut], text[cut:]


def tag_of(comment: str) -> str:
    """The tag a trailing comment names: its last version-shaped word, or nothing."""
    for word in reversed(comment.split()):
        candidate = word.rsplit("@", 1)[-1]

        if VERSION_PATTERN.match(candidate):
            return candidate

    return ""


def pins_of(line: str) -> list[Pin]:
    """The pins a YAML line sets as `uses`, in the order the keys appear on it."""
    code = strip_comment(line)
    masked = mask_quotes(code)
    pins: list[Pin] = []

    for found in KEY_PATTERN.finditer(masked):
        before = masked[:found.start()].rstrip()

        if before and before[-1] not in KEY_DELIMITERS:
            continue

        value, after = scalar(line[found.end():])
        comment = COMMENT_PATTERN.search(after)
        pins.append(Pin(value, tag_of(comment.group(1)) if comment else ""))

    return pins


def previous_value_pin(lines: list[str], number: int, numbers: set[int], inside: set[int]) -> Pin | None:
    """The pin whose value is at `number` and whose key sits on the line above it, unedited."""
    if number < 2 or number - 1 in numbers or number - 1 in inside:
        return None

    keys = pins_of(lines[number - 2])

    if not keys or keys[-1].value:
        return None

    return continued_value(keys[-1], lines, number - 1)


def continued_value(pin: Pin, lines: list[str], number: int) -> Pin:
    """A pin whose value sits on the line after its key, where YAML allows it."""
    if pin.value or number >= len(lines):
        return pin

    following = lines[number]

    if len(following) - len(following.lstrip(" ")) <= indent_of(lines[number - 1]):
        return pin

    value, after = scalar(following.strip())

    if not value:
        return pin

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

        if BLOCK_PATTERN.search(strip_comment(line)):
            indent = indent_of(line)

    return inside


def is_workflow(path: str) -> bool:
    """Whether a path is a workflow or an action file: the two places a `uses:` key runs."""
    if not path.endswith(WORKFLOW_SUFFIXES):
        return False

    return WORKFLOW_DIRECTORY in path or path.rsplit("/", 1)[-1] in ACTION_FILES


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

    if value.startswith("docker://"):
        if "@sha256:" in value:
            return f"not checked: {value}, a Docker image digest"

        return f"not pinned to a commit: {value}"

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

        pins = pins_of(lines[number - 1])

        if pins:
            facts.extend(fact_of(continued_value(pin, lines, number), lookup) for pin in pins)
            continue

        pin = previous_value_pin(lines, number, numbers, inside)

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
        if is_workflow(path):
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
