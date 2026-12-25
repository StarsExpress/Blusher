"""Check the action pins a diff adds against the tags their comments name.

Dev-only tool: the code-review workflow runs it to write `facts.txt` before the reviewer reads the
diff, and the shipped package does not carry it. Each changed workflow or `action.yml` is parsed with
PyYAML, so a `uses:` inside a `run: |` scalar, a quoted value or a Markdown example is never a pin.

Usage (from the repository root):
    python -m tools.pin_check --diff pr.raw
    python -m tools.pin_check --diff pr.raw --root .
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml

except ImportError:
    yaml = None

HEADER_PREFIX = "diff --git "
HUNK_PREFIX = "@@ "
TAG_PREFIX = "refs/tags/"
WORKFLOW_DIRECTORY = ".github/workflows/"
WORKFLOW_SUFFIXES = (".yml", ".yaml")
ACTION_FILES = ("action.yml", "action.yaml")
PUNCTUATION = ".,;:"

HUNK_PATTERN = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
REFERENCE_PATTERN = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
MOVING_PATTERN = re.compile(r"^v[0-9]+$")
VERSION_PATTERN = re.compile(r"^(?:v[0-9][0-9A-Za-z._+-]*|[0-9]+\.[0-9][0-9A-Za-z._+-]*)$")
COMMENT_PATTERN = re.compile(r"#\s*(.+)$")
PARSER_MISSING = "PyYAML is not installed; run `python -m pip install pyyaml`."

TagLookup = Callable[[str], dict[str, str] | None]


@dataclass(frozen=True)
class Pin:
    """One `uses:` value, the lines it spans, and the tag its trailing comment names."""

    start_line: int
    end_line: int
    value: str
    tag: str


def tag_of(comment: str) -> str:
    """The tag a trailing comment names: its first v-prefixed version, else its first dotted one."""
    words = [word.rsplit("@", 1)[-1].rstrip(PUNCTUATION) for word in comment.split()]
    tagged = [word for word in words if VERSION_PATTERN.match(word)]

    for word in tagged:
        if word.startswith("v"):
            return word

    return tagged[0] if tagged else ""


def mapping_nodes(root: yaml.Node) -> Iterator[yaml.MappingNode]:
    """Every mapping in a document's node tree, in no particular order."""
    stack: list[yaml.Node] = [root]

    while stack:
        node = stack.pop()

        if isinstance(node, yaml.MappingNode):
            yield node

            for key, value in node.value:
                stack.append(key)
                stack.append(value)

        elif isinstance(node, yaml.SequenceNode):
            stack.extend(node.value)


def tag_after(lines: list[str], node: yaml.ScalarNode) -> str:
    """The tag named by the comment that follows a scalar value.

    A block scalar (`|` or `>`) takes its comment on the indicator line, where the value begins;
    every other scalar takes it on the line where the value ends. Nothing past the value is read.
    """
    if node.style in ("|", ">"):
        row, column = node.start_mark.line, node.start_mark.column

    else:
        row, column = node.end_mark.line, node.end_mark.column

    if row >= len(lines):
        return ""

    comment = COMMENT_PATTERN.search(lines[row][column:])

    return tag_of(comment.group(1)) if comment else ""


def pins_in(text: str) -> list[Pin]:
    """Every `uses` key in a YAML document, with the line it sits on and its tag."""
    root = yaml.compose(text)

    if root is None:
        return []

    lines = text.splitlines()
    found: list[tuple[int, int, Pin]] = []

    for mapping in mapping_nodes(root):
        for key, value in mapping.value:
            if not isinstance(key, yaml.ScalarNode) or key.value != "uses":
                continue

            if not isinstance(value, yaml.ScalarNode):
                continue

            pin = Pin(
                value.start_mark.line + 1,
                value.end_mark.line + 1,
                value.value,
                tag_after(lines, value),
            )
            found.append((value.start_mark.line, value.start_mark.column, pin))

    return [pin for _, _, pin in sorted(found, key=lambda entry: entry[:2])]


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


def is_workflow(path: str) -> bool:
    """Whether a path is a workflow or an action file: the two places a `uses:` key runs."""
    if not path.endswith(WORKFLOW_SUFFIXES):
        return False

    return WORKFLOW_DIRECTORY in path or path.rsplit("/", 1)[-1] in ACTION_FILES


def workspace_text(root: Path, path: str) -> str | None:
    """The text of a file in the workspace, or None when it cannot be read."""
    if path.startswith("/") or ".." in Path(path).parts:
        return None

    try:
        return Path(root, path).read_text(encoding="utf-8", errors="replace")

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
    text = workspace_text(root, path)

    if text is None:
        return [f"not checked: {path}, the file could not be read"]

    try:
        pins = pins_in(text)

    except yaml.YAMLError:
        return [f"not checked: {path}, the file is not valid YAML"]

    return [
        fact_of(pin, lookup)
        for pin in pins
        if any(pin.start_line <= number <= pin.end_line for number in numbers)
    ]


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
    """Print the facts file; 0 when it ran, 2 when it could not."""
    options = parse_args(argv)

    if yaml is None:
        print(PARSER_MISSING, file=sys.stderr)
        return 2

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
