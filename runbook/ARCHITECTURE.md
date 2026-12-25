# Architecture

> **Load when:** you are about to change `src/blusher/`, `hooks/` or `dsh/`, or you need to say how the
> pieces fit without reading them all.

## What Ships, And What Only Builds It

The product is `src/blusher/`: the `blusher` command, the `hook` subcommand, and the three checks. The
plugin carries wiring only — `hooks/hooks.json`, `scripts/check.py`, `commands/check.md`,
`.claude-plugin/` and the `dsh/` bundle. `tools/` is development tooling and never ships: the byte of
truth for the house style is a dev tool, the pin check the review workflow runs is another, and the
product's style check is its own copy of the rules.

## The Boundaries

```mermaid
flowchart LR
    project[Project repository] -->|"pyproject.toml: [tool.blusher]"| checks[Blusher checks]
    cli["blusher check PATH"] --> checks
    hook["blusher hook (Stop)"] --> checks
    claude[Claude Code plugin] -->|"scripts/check.py"| hook
    dsh[DSH bundle] -->|"python3 -m blusher hook"| hook
    checks --> report[Report: 0 clean, 1 findings, 2 did not run]
```

A project installs Blusher or does not. It imports nothing else, shares no schema with anything, and
reads no other tool's configuration: a project's appearance is its whole concern.

## Modules

| Module | What it holds |
|---|---|
| `cli.py` | the argument parser, `check` and `hook`, and the exit codes |
| `config.py` | discovery and validation of `[tool.blusher]` |
| `sources.py` | what a check reads: Python files, skipped folders, `exclude`, and each path's ignored rule ids |
| `findings.py` | one `Finding` (check, rule, path, position, message), its one-line form, key and order |
| `checks/format.py` | whitespace no formatter would leave behind |
| `checks/style.py` | the rules a formatter cannot see |
| `checks/names.py` | how functions, classes and bound names are spelled |
| `hook.py` | the Stop decision and the one file of state it keeps |

## The Check Pipeline

```mermaid
flowchart TD
    target["Target: file, folder, or --content"] --> kind{Which?}
    kind -->|"file"| one["That file only, exclude ignored"]
    kind -->|"folder"| walk["Python files under it, minus exclude"]
    kind -->|"--content"| stdin["stdin text, as the file --path names"]
    one --> config["Nearest pyproject.toml above it"]
    walk --> config
    stdin --> config
    config --> validate{Table valid?}
    validate -->|"no"| exit2["exit 2, stderr says why"]
    validate -->|"yes"| ignore["Each path's matching overrides: rule ids off"]
    ignore --> run["Run the selected checks"]
    run --> clean{Findings?}
    clean -->|"none"| exit0["exit 0, the clean line"]
    clean -->|"some"| exit1["print each finding, exit 1"]
```

Three ways in, one pipeline. A folder is walked and `exclude` applies. A named file is checked as that
one file and `exclude` does not skip it, because the caller named it on purpose. `--content` reads stdin
as the file `--path` names and writes nothing, for a write hook whose text has not landed yet.

Every input becomes a `Source`: a display path, its text (or why it could not be read), and the rule ids
its path's overrides switch off. The checks read sources and never the filesystem, so a file, a folder
and stdin produce the same kind of finding.

An override matches the path relative to the folder of the `pyproject.toml` that carries it, so
`tests/**` means the same thing whether the target is the repository or `tests`. Every matching entry
contributes its ids (a union). `exclude` runs first and removes the path; an override only removes named
rules.

The three checks see the same sources and each returns findings; `cli.py` sorts them by path, line,
column, check, rule and message, so two runs over one tree print the same report. Every finding names a
rule id, `[check:rule]`; the ids are a configuration contract, so an override can name one and a message
rewrite cannot quietly change what an override means.

## The Stop Hook

Two events feed it. `PostToolUse` runs `blusher hook --mark`: it records the Python file the write
touched in the session's state file, and when the project sets `post-write-feedback = true` it also
checks that one file and exits 2 with the findings on stderr, which both hosts hand to the model in the
same turn. `Stop` reads the marked list and checks those files, or the whole repository when the project
sets `hook-scope = "repository"`. A session that wrote nothing checks nothing, so a legacy repository is
not blocked on findings that predate the session.

The root is the folder whose `pyproject.toml` carries the table; the event's `cwd` only starts the
search, so a stop from a subdirectory is the same session as one from the repository root. `exclude`
applies to the marked files as well, because a marked path is a consequence of a write, not a path the
caller named.

The state file lives under the system temp folder, named by the repository and the session, and holds
three things: the marked paths, the signature of the findings the hook last blocked on, and how many
times it has blocked without a clean stop.

```mermaid
stateDiagram-v2
    [*] --> Clean: no findings
    Clean --> Clean: pass, state removed
    Clean --> Blocked: findings, new signature, blocks < 5
    Blocked --> Warned: same signature
    Warned --> Warned: same signature
    Blocked --> Blocked: different signature, blocks < 5
    Warned --> Blocked: different signature, blocks < 5
    Blocked --> Warned: sixth block without a pass
    Warned --> Clean: findings fixed
```

A block puts `{"decision": "block", "reason": ...}` on stdout; a warning puts `{"systemMessage": ...}`.
Either way the process exits 0: a hook with a non-zero exit reports itself as broken, not as a finding.

The host's `stop_hook_active` is ignored on purpose. In a session with more than one Stop gate it says
that some gate blocked the turn, not that this set of findings was ever seen; trusting it would let a
new finding through exactly when another gate fired first. The session's own block count is the cap
instead: five blocks since the last clean stop, then warnings until a clean stop resets the count.

## The Checks

| Check | Rules |
|---|---|
| `format` | trailing whitespace, tab indentation, CRLF, more than two blank lines in a row, exactly one final newline |
| `style` | module docstring, type hints on every parameter and return, blank line before `elif`/`else`/`except`/`finally`, the configured line length, comment and docstring paragraphs end in `. ? !`, module constants above the first function or class (a constant that uses one of them is exempt), at most six statements in a row without a blank line, a blank line after a nested block ends |
| `names` | functions are `snake_case` (unittest's lifecycle names and `visit_` + `CapWords` excepted), classes are `CapWords`, no known abbreviation and no one-letter name outside `allowed-short-names`, no bound name hides a builtin (a class-body attribute is not a shadow), module constants may be `UPPER_SNAKE_CASE`; the opt-in `dataframe-name` asks a name from a DataFrame factory to end in `_df` |

A file that cannot be read or parsed is a finding of the check that needed it, never a silent skip. The
checks read Python files only; the product makes no claim about other languages in v0.

The rule ids, in the order the report lists them:

| Check | Rule ids |
|---|---|
| `format` | `trailing-whitespace`, `tab-indentation`, `crlf-line-ending`, `blank-line-run`, `final-newline` |
| `style` | `module-docstring`, `type-hints`, `blank-before-branch`, `line-length`, `comment-period`, `docstring-period`, `constants-above-functions`, `statement-wall`, `blank-after-nested` |
| `names` | `snake-case`, `cap-words`, `abbreviation`, `builtin-shadow`, `dataframe-name` (opt-in) |

`unreadable` and `syntax` are diagnostics rather than rules, with ids so an override can reach them.

## Configuration

`[tool.blusher]` lives in a `pyproject.toml`, found by walking up from the target. The nearest table is
used whole: no key is merged from a file farther up, because a merge is how a policy becomes a second
implementation of resolution. `line-length`, `exclude`, `checks`, `overrides`, `hook-scope`,
`extra-rules`, `dataframe-factories` and `allowed-short-names` are the keys; anything else is an error,
and so is a value of the wrong type. `hook-scope` is `"changed"` (the files the session wrote) or
`"repository"` (the whole tree at every stop). `extra-rules` names rules that are off by default
(`dataframe-name` today), `dataframe-factories` replaces the call names that rule matches,
`allowed-short-names` replaces the one-letter allowlist that `abbreviation` uses (an empty list allows
none), and `post-write-feedback` turns the per-write check on.

`[[tool.blusher.overrides]]` entries are validated at load time: a `path` glob, a non-empty `ignore`
list of known rule ids, and no other key. An unknown id stops the run, because a rule switched off by a
typo must not look like a clean file.

## Packaging

`plugin.json`, `marketplace.json` and `blusher.__version__` name the same version; `hooks/hooks.json`
points at `scripts/check.py` through `${CLAUDE_PLUGIN_ROOT}`; the `dsh/` bundle names the same version
and runs `python3 -m blusher hook`. The wheel ships `src/blusher/` and nothing from `tools/`.
