"""What `tools/pin_check.py` reports for every shape a diff can hold.

`TAGS` stands in for `git ls-remote`, so no case touches the network: a repository it does not name
is one whose listing could not be fetched.
"""

from __future__ import annotations

from pathlib import Path

from tools.pin_check import added_lines, facts_for_diff, pins_of

CHECKOUT = "11bd71901bbe5b1630ceea73d27597364c9af683"
CLAUDE = "bbf0250c9672175517039bce8e01e0ec1dfc7b23"
SPARE = "0123456789abcdef0123456789abcdef01234567"
OTHER = "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef"

TAGS = {
    "actions/checkout": {"v4.2.2": CHECKOUT, "v4": CHECKOUT, "v1.2.3": CHECKOUT},
    "anthropics/claude-code-action": {"v1.0.298": CLAUDE, "v1.0.298^{}": CLAUDE},
    "github/codeql-action": {"v3.28.0": CHECKOUT},
    "octo/reusable": {"v1": SPARE},
}

VERIFIED = "verified: actions/checkout@11bd719 is the commit of tag v4.2.2"


def diff_of(path: str, *lines: str) -> str:
    """A one-file diff that adds the given lines, with no context around them."""
    added = "\n".join(f"+{line}" for line in lines)

    return (
        f"diff --git a/{path} b/{path}\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        f"{added}\n"
    )


def workspace(tmp_path: Path, path: str, *lines: str) -> str:
    """Write the new file where the diff says it is, and return a diff that adds every line."""
    target = tmp_path / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return diff_of(path, *lines)


def facts(tmp_path: Path, *diffs: str) -> list[str]:
    """The facts lines for the given diffs, read against the given workspace."""
    return facts_for_diff(added_lines("\n".join(diffs)), tmp_path, TAGS.get)


def test_a_correct_pin_is_verified(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2")

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_moving_tag_says_it_moves(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", f"      - uses: actions/checkout@{CHECKOUT} # v4")

    assert facts(tmp_path, diff) == [
        "verified: actions/checkout@11bd719 is the commit of tag v4, which is a moving tag"
    ]


def test_a_wrong_commit_is_a_mismatch(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", f"      - uses: actions/checkout@{OTHER} # v4.2.2")

    assert facts(tmp_path, diff) == [
        "mismatch: actions/checkout@deadbee, but tag v4.2.2 is 11bd719"
    ]


def test_a_tag_the_repository_lacks_is_a_mismatch(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", f"      - uses: actions/checkout@{CHECKOUT} # v9.9.9")

    assert facts(tmp_path, diff) == [
        "mismatch: actions/checkout@11bd719, but the repository has no tag v9.9.9"
    ]


def test_a_pin_without_a_tag_is_named(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", f"      - uses: actions/checkout@{CHECKOUT}")

    assert facts(tmp_path, diff) == [
        "no tag named: actions/checkout@11bd719 has no tag in its comment"
    ]


def test_a_comment_before_the_tag_still_names_it(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", f"      - uses: actions/checkout@{CHECKOUT} # pin v1.2.3")

    assert facts(tmp_path, diff) == [
        "verified: actions/checkout@11bd719 is the commit of tag v1.2.3"
    ]


def test_a_quoted_value_is_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path, ".github/workflows/ci.yml", f'      - uses: "actions/checkout@{CHECKOUT}" # v4.2.2'
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_quoted_key_is_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path, ".github/workflows/ci.yml", f'        "uses": actions/checkout@{CHECKOUT} # v4.2.2'
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_flow_style_step_is_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path, ".github/workflows/ci.yml", f"      - {{ uses: actions/checkout@{CHECKOUT} }} # v4.2.2"
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_flow_step_reads_the_uses_key_and_not_a_value_that_names_it(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        f'      - {{ name: "reuses: x", uses: actions/checkout@{CHECKOUT} }} # v4.2.2',
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_subpath_action_is_looked_up_by_its_first_two_segments(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path, ".github/workflows/ci.yml", f"      - uses: github/codeql-action/init@{CHECKOUT} # v3.28.0"
    )

    assert facts(tmp_path, diff) == [
        "verified: github/codeql-action/init@11bd719 is the commit of tag v3.28.0"
    ]


def test_a_reusable_workflow_pin_is_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        f"      - uses: octo/reusable/.github/workflows/ci.yml@{SPARE} # v1",
    )

    assert facts(tmp_path, diff) == [
        "verified: octo/reusable/.github/workflows/ci.yml@0123456 is the commit of tag v1, "
        "which is a moving tag"
    ]


def test_a_quoted_path_in_the_header_is_read(tmp_path: Path) -> None:
    path = ".github/workflows/with space.yml"
    target = tmp_path / path
    target.parent.mkdir(parents=True)
    line = f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2"
    target.write_text(line + "\n", encoding="utf-8")
    diff = (
        f'diff --git "a/{path}" "b/{path}"\n'
        f'--- "a/{path}"\n'
        f'+++ "b/{path}"\n'
        "@@ -0,0 +1,1 @@\n"
        f"+{line}\n"
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_uses_line_inside_a_block_scalar_is_not_a_pin(tmp_path: Path) -> None:
    lines = [
        "      - name: Run",
        "        run: |",
        "          uses: actions/checkout@v4 # v4.2.2",
        f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2",
    ]
    diff = workspace(tmp_path, ".github/workflows/ci.yml", *lines)

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_markdown_example_is_not_a_pin(tmp_path: Path) -> None:
    diff = workspace(tmp_path, "docs/USAGE.md", f"- uses: actions/checkout@{CHECKOUT} # v4.2.2")

    assert facts(tmp_path, diff) == ["no pinned actions in this diff"]


def test_a_ref_that_is_not_a_commit_says_so(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", "      - uses: actions/checkout@v7 # v7")

    assert facts(tmp_path, diff) == ["not pinned to a commit: actions/checkout@v7"]


def test_a_local_action_says_so(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", "      - uses: ./.github/actions/build")

    assert facts(tmp_path, diff) == ["local action: ./.github/actions/build"]


def test_a_name_that_is_not_a_repository_says_so(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path, ".github/workflows/ci.yml", f'      - uses: "a;b@{CHECKOUT}" # v1'
    )

    assert facts(tmp_path, diff) == [f"not checked: a;b@{CHECKOUT}, not a repository name"]


def test_an_unreachable_repository_is_not_checked(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path, ".github/workflows/ci.yml", f"      - uses: nobody/nothing@{CHECKOUT} # v1"
    )

    assert facts(tmp_path, diff) == [
        "not checked: nobody/nothing, the tag list could not be fetched"
    ]


def test_a_file_missing_from_the_workspace_is_reported(tmp_path: Path) -> None:
    diff = diff_of(".github/workflows/gone.yml", f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2")

    assert facts(tmp_path, diff) == [
        "not checked: .github/workflows/gone.yml, the file could not be read"
    ]


def test_a_path_outside_the_workspace_is_reported(tmp_path: Path) -> None:
    diff = diff_of("../.github/workflows/outside.yml", f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2")

    assert facts(tmp_path, diff) == [
        "not checked: ../.github/workflows/outside.yml, the file could not be read"
    ]


def test_a_diff_without_pins_says_so(tmp_path: Path) -> None:
    diff = workspace(tmp_path, "runbook/README.md", "# Nothing pinned here.")

    assert facts(tmp_path, diff) == ["no pinned actions in this diff"]

def test_a_block_scalar_after_a_dash_ends_at_the_key_column(tmp_path: Path) -> None:
    lines = [
        "      - if: >-",
        "          always()",
        f"        uses: actions/checkout@{CHECKOUT} # v4.2.2",
    ]
    diff = workspace(tmp_path, ".github/workflows/ci.yml", *lines)

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_comment_that_ends_in_a_greater_than_opens_no_block(tmp_path: Path) -> None:
    lines = [
        "      - name: Setup # <matrix>",
        f"        uses: actions/checkout@{CHECKOUT} # v4.2.2",
    ]
    diff = workspace(tmp_path, ".github/workflows/ci.yml", *lines)

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_quoted_value_that_names_uses_is_not_the_pin(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        '      - { name: "it uses: ./x", uses: evil/action@main }',
    )

    assert facts(tmp_path, diff) == ["not pinned to a commit: evil/action@main"]


def test_a_flow_sequence_on_one_line_is_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        f"      steps: [{{ uses: actions/checkout@{CHECKOUT} }}] # v4.2.2",
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_flow_mapping_after_a_key_is_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        f"    call: {{ uses: octo/reusable/.github/workflows/ci.yml@{SPARE} }} # v1",
    )

    assert facts(tmp_path, diff) == [
        "verified: octo/reusable/.github/workflows/ci.yml@0123456 is the commit of tag v1, "
        "which is a moving tag"
    ]


def test_a_bare_number_in_the_comment_is_not_the_tag(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2 node 20",
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_date_in_the_comment_is_not_the_tag(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2 as of 2026-01-01",
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_value_on_the_next_line_is_read(tmp_path: Path) -> None:
    lines = ["      - uses:", f"          actions/checkout@{CHECKOUT} # v4.2.2"]
    diff = workspace(tmp_path, ".github/workflows/ci.yml", *lines)

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_uses_key_outside_a_workflow_is_not_read(tmp_path: Path) -> None:
    diff = workspace(tmp_path, "docker-compose.yml", "services: { x: { uses: actions/checkout@v4 } }")

    assert facts(tmp_path, diff) == ["no pinned actions in this diff"]


def test_an_action_file_is_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path, ".github/actions/build/action.yml", f"  - uses: actions/checkout@{CHECKOUT} # v4.2.2"
    )

    assert facts(tmp_path, diff) == [VERIFIED]
def test_a_commented_out_step_is_not_a_pin(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", "# - uses: actions/checkout@v4")

    assert facts(tmp_path, diff) == ["no pinned actions in this diff"]


def test_two_keys_on_one_line_are_both_read(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        f"      steps: [{{uses: actions/checkout@{CHECKOUT}}}, {{uses: evil/action@main}}] # v4.2.2",
    )

    assert facts(tmp_path, diff) == [
        VERIFIED,
        "not pinned to a commit: evil/action@main",
    ]


def test_an_apostrophe_does_not_hide_the_key(tmp_path: Path) -> None:
    diff = workspace(
        tmp_path,
        ".github/workflows/ci.yml",
        "      - { name: Bob's, uses: 'evil/action@main' }",
    )

    assert facts(tmp_path, diff) == ["not pinned to a commit: evil/action@main"]


def test_a_value_line_edited_alone_is_read(tmp_path: Path) -> None:
    path = ".github/workflows/ci.yml"
    target = tmp_path / path
    target.parent.mkdir(parents=True)
    target.write_text(
        f"      - uses:\n          actions/checkout@{CHECKOUT} # v4.2.2\n", encoding="utf-8"
    )
    diff = (
        f"diff --git a/{path} b/{path}\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        "@@ -1,1 +1,2 @@\n"
        "       - uses:\n"
        f"+          actions/checkout@{CHECKOUT} # v4.2.2\n"
    )

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_docker_tag_is_a_mutable_ref(tmp_path: Path) -> None:
    diff = workspace(tmp_path, ".github/workflows/ci.yml", "      - uses: docker://alpine:3")

    assert facts(tmp_path, diff) == ["not pinned to a commit: docker://alpine:3"]


def test_a_docker_digest_is_not_checked(tmp_path: Path) -> None:
    digest = "sha256:" + "0" * 64
    diff = workspace(tmp_path, ".github/workflows/ci.yml", f"      - uses: docker://alpine@{digest}")

    assert facts(tmp_path, diff) == [f"not checked: docker://alpine@{digest}, a Docker image digest"]

def test_the_same_pin_on_two_lines_is_reported_once(tmp_path: Path) -> None:
    line = f"      - uses: actions/checkout@{CHECKOUT} # v4.2.2"
    diff = workspace(tmp_path, ".github/workflows/ci.yml", line, line)

    assert facts(tmp_path, diff) == [VERIFIED]


def test_a_line_that_sets_no_pin_is_none() -> None:
    assert pins_of("      - name: check") == []
    assert pins_of("      - run: echo uses: x") == []
