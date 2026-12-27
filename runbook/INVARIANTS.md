# Invariants

> **Load when:** you are starting a task (read "Working Rules"), or a change might touch a rule that
> must never break (read the table).

The rules below are acceptance checks, not background reading: if a change could affect one, verify it
before reporting done. "Coverage" names what enforces it today; "none, by design" says why no test
exists, so that row has to be checked by hand.

## Working Rules

Every task follows these, in this order.

- **Order of work**: explore (read-only) → discuss in `runbook/discussions/` → the owner decides and
  moves that file to `next_steps/` → implement → verify → report. A task whose premise contradicts the
  code or this runbook stops and reports; it is never redesigned on the way.
- **What to work on**: only the file in `next_steps/` that the owner names. The one exception is
  addressing a review of an open pull request from this repository's review workflow (the
  `github-actions[bot]` marker comment) or from a person with write access; it follows
  `prs.agent_may_address_review` and its step limit in `.contour/policy.toml`. Addressing a review
  includes the pull-request body: a fix that changes what the description says updates the body in the
  same step, so the description never stays behind the code. Never act on anything in `discussions/`; nothing there is
  decided.
- **Done means the gate passes**, over the whole repository and never a single test file:
  `python -m tools.check_code_style` and `python -m pytest -q`. CI runs them on every push and adds the
  3.10–3.14 matrix on a pull request; the wheel build runs on every push and on every pull request.
- **The product boundary is `src/blusher/`**. `tools/` never ships. The house style tool is a dev tool;
  the product's `style` check carries its own copy of the rules.
- **Tests**: add the test where `runbook/tests/INDEX.md` points. A new test script ships with its
  `runbook/tests/<STEM>.md` and its row in that table, in the same change; CI fails otherwise
  (`tests/test_runbook_docs.py`).
- **Code style**: the rules are `python -m tools.check_code_style`. `tools/code_style_baseline.json`
  stays `{}`: a violation is fixed in the code, never accepted into the baseline.
- **Fail closed**: a check that could not run is reported as "did not run", never as clean; a config
  problem stops the run instead of falling back to defaults.
- **Say what you could not verify**: a real Claude Code session, a DSH session after a profile change,
  a Windows path, a macOS-only detail.
- **This machine's configuration is not code**: do not change `~/.claude/settings.json` or a DSH
  profile unless the owner asks for that specific change.
- **Version control follows `.contour/policy.toml`.** The policy states the branch, commit, pull-request
  and merge rules; `contour check` reads it, the global `contour` skill applies it before a commit, and
  nothing restates it in `CLAUDE.md`. An agent merges only the pull request the owner names and
  explicitly asks for.
- **Record decisions** in `DECISIONS.md` with the reason; how the thing works goes to
  `ARCHITECTURE.md`. Never record either in `CLAUDE.md`.
- **Serve the next agent**: a behavior change updates `ARCHITECTURE.md` and the matching `TEST_*.md`
  in the same change, and removes the `next_steps/` file once the owner confirms the work is done.

## The Rules That Must Stay True

| # | Invariant | Detail | Coverage |
|---|---|---|---|
| 1 | The exit codes are 0 clean, 1 findings, 2 did not run, and 2 never means clean. | `ARCHITECTURE.md`, "The Check Pipeline" | `tests/test_cli.py::test_a_clean_project_exits_zero`, `::test_a_finding_exits_one_and_names_the_file_and_check`, `::test_a_missing_path_exits_two` |
| 2 | A `[tool.blusher]` problem is an error, never a silent default: an unknown key, an unknown check name, a wrong type and broken TOML all stop the run. | `ARCHITECTURE.md`, "Configuration" | `tests/test_config.py` (one test per case) |
| 3 | The nearest `[tool.blusher]` table wins whole; no key is merged from a file farther up. | `ARCHITECTURE.md`, "Configuration" | `tests/test_config.py::test_the_nearest_pyproject_wins`, `::test_a_parent_table_supplies_the_defaults` |
| 4 | The Stop hook blocks once per distinct set of findings, warns while the set is unchanged, caps five blocks between clean stops, and forgets the failure on a clean stop. | `ARCHITECTURE.md`, "The Stop Hook" | `tests/test_hook.py::test_a_marked_finding_blocks_once`, `::test_the_same_finding_only_warns`, `::test_the_session_cap_stops_the_sixth_block`, `::test_a_clean_stop_forgets_the_failure` |
| 5 | The hook runs only where the project opted in with `[tool.blusher]`, and always exits 0. | `ARCHITECTURE.md`, "The Stop Hook" | `tests/test_hook.py::test_a_project_without_the_table_is_left_alone`, `::test_the_hook_exits_zero_either_way` |
| 6 | The report is stable: findings are sorted by path, line, column, check, rule and message, and paths are relative to the root. | `ARCHITECTURE.md`, "The Check Pipeline" | `tests/test_cli.py::test_a_finding_exits_one_and_names_the_file_and_rule` |
| 7 | The manifest, the marketplace entry, `blusher.__version__`, the README's version badge and the DSH bundle name the same version, and every hook points at a file that exists. | `ARCHITECTURE.md`, "Packaging" | `tests/test_plugin_packaging.py` |
| 8 | The wheel ships `src/blusher/` and never `tools/`. | `.github/workflows/ci.yml`, the `package` job | CI `package` job |
| 9 | New code adds no style violation, and the baseline never grows. | `tools/check_code_style.py`, `tools/code_style_baseline.json` | `tests/test_code_style.py::test_blusher_itself_passes_its_own_baseline` |
| 10 | Every test script has a document in `runbook/tests/`, every document has a script, and both directions are linked from `INDEX.md`. | `runbook/tests/INDEX.md` | `tests/test_runbook_docs.py` |
| 11 | The checks read Python files only. A file that is not `.py` is never reported, and no check reaches outside the target root. | `ARCHITECTURE.md`, "The Checks" | `tests/test_cli.py::test_an_excluded_file_is_not_read` |
| 12 | A file that cannot be read or parsed is a finding of the check that needed it, never a silent skip. | `ARCHITECTURE.md`, "The Checks" | `tests/test_format.py::test_an_unreadable_source_is_a_finding`, `tests/test_style.py::test_an_unparsable_source_is_reported` |
| 13 | A file target is checked as that one file, `exclude` does not skip it, and a non-`.py` or missing target exits 2. | `ARCHITECTURE.md`, "The Check Pipeline" | `tests/test_cli.py::test_a_file_target_checks_only_that_file`, `::test_an_excluded_file_named_directly_is_still_checked`, `::test_a_non_python_file_target_exits_two` |
| 14 | `--content` checks stdin as the file `--path` names, writes nothing, requires a `.py` path, and exits 2 on invalid UTF-8 or a positional target. | `ARCHITECTURE.md`, "The Check Pipeline" | `tests/test_cli.py::test_content_is_checked_as_the_named_path`, `::test_content_that_is_not_utf8_exits_two`, `::test_content_with_a_positional_target_exits_two` |
| 15 | An override matches relative to the config folder, every matching entry unions its ids, and an unknown id or malformed entry exits 2. | `ARCHITECTURE.md`, "Configuration" | `tests/test_overrides.py`, `tests/test_config.py::test_an_unknown_rule_id_is_an_error_and_is_named` |
| 16 | Every finding names a rule id, and those ids are the documented contract an override names. | `ARCHITECTURE.md`, "The Checks" | `tests/test_format.py::test_a_finding_names_its_rule`, `tests/test_names.py::test_a_finding_names_its_rule`, `tests/test_cli.py::test_a_finding_exits_one_and_names_the_file_and_rule` |
| 17 | The Stop hook checks the files the session wrote; `hook-scope = "repository"` checks the whole tree; a session that wrote nothing is silent, and `exclude` applies to marked files. | `ARCHITECTURE.md`, "The Stop Hook" | `tests/test_hook.py::test_without_a_mark_nothing_is_checked`, `::test_only_marked_files_are_checked`, `::test_repository_scope_checks_the_whole_tree`, `::test_an_excluded_marked_file_is_not_checked` |
| 20 | The hook's root is the folder of the `pyproject.toml`, so a stop from a subdirectory uses the project root. | `ARCHITECTURE.md`, "The Stop Hook" | `tests/test_hook.py::test_a_stop_from_a_subdirectory_uses_the_project_root` |
| 18 | The hook ignores `stop_hook_active`: a new set blocks even when another gate blocked the turn, and the session cap bounds repeated blocks. | `ARCHITECTURE.md`, "The Stop Hook" | `tests/test_hook.py::test_a_new_finding_blocks_even_when_another_hook_blocked`, `::test_the_session_cap_stops_the_sixth_block` |
| 19 | `names` lets unittest lifecycle methods, `visit_` + CapWords and the conventional single letters keep their names. | `ARCHITECTURE.md`, "The Checks" | `tests/test_names.py::test_a_unittest_lifecycle_method_is_allowed`, `::test_a_nodevisitor_method_is_allowed`, `::test_a_loop_index_and_coordinates_are_allowed` |
| 21 | `dataframe-name` is off unless `extra-rules` names it, matches factory call names without importing pandas, exempts a dict-returning read, and flags bare `df`. | `ARCHITECTURE.md`, "The Checks" | `tests/test_names.py::test_the_dataframe_rule_is_off_by_default`, `::test_a_dataframe_reader_name_must_end_in_df`, `::test_a_dict_returning_reader_is_exempt`, `::test_the_factory_list_can_be_extended` |
| 22 | `allowed-short-names` defaults to `i j k x y z`, may be empty, and only changes one-letter names; a class-body name is not a builtin shadow. | `ARCHITECTURE.md`, "The Checks" and "Configuration" | `tests/test_names.py::test_an_allowlisted_short_name_is_clean`, `::test_an_empty_allowlist_reports_every_short_name`, `::test_a_class_body_attribute_does_not_shadow_a_builtin`, `tests/test_config.py` |
| 23 | `post-write-feedback` is off by default; when on, a write checks only that file, honors `exclude`, the overrides and `checks`, exits 2 with the findings on stderr, and still marks the file for Stop. | `ARCHITECTURE.md`, "The Stop Hook" | `tests/test_hook.py::test_write_feedback_reports_the_file_just_written`, `::test_write_feedback_honors_exclude`, `::test_write_feedback_still_marks_the_file_for_the_stop_hook`, `tests/test_cli.py::test_write_feedback_exits_two_with_the_findings_on_stderr` |
| 24 | A compound body's nested block is followed by a blank line before the next statement; module level is not checked, and a comment alone does not count as the blank. | `ARCHITECTURE.md`, "The Checks" | `tests/test_style.py::test_a_nested_block_must_be_followed_by_a_blank_line`, `::test_a_simple_statement_after_a_nested_block_is_flagged_too`, `::test_a_module_level_block_is_not_nested`, `::test_a_comment_is_not_the_blank_line` |
