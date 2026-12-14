# Architecture

> **Load when:** you are about to change `src/blusher/`, `hooks/` or `dsh/`, or you need to say how the
> pieces fit without reading them all.

## What Ships, And What Only Builds It

The product is `src/blusher/`: the `blusher` command, the `hook` subcommand, and the three checks. The
plugin carries wiring only — `hooks/hooks.json`, `scripts/check.py`, `commands/check.md`,
`.claude-plugin/` and the `dsh/` bundle. `tools/` is development tooling and never ships: the byte of
truth for the house style is a dev tool, and the product's style check is its own copy of the rules.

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
| `sources.py` | which files are read: Python only, skipped folders, `exclude` patterns |
| `findings.py` | one `Finding`, its one-line form, its key and the report order |
| `checks/format.py` | whitespace no formatter would leave behind |
| `checks/style.py` | the rules a formatter cannot see |
| `checks/names.py` | how functions, classes and bound names are spelled |
| `hook.py` | the Stop decision and the one file of state it keeps |

## The Check Pipeline

```mermaid
flowchart TD
    target[Target: file or folder] --> root[Root folder]
    root --> config["Nearest pyproject.toml with [tool.blusher]"]
    config -->|"none"| defaults[Defaults: length 100, all three checks]
    config -->|"a table"| validate{Valid?}
    validate -->|"no"| exit2["exit 2, stderr says why"]
    validate -->|"yes"| files["Python files under root, minus exclude"]
    defaults --> files
    files --> run["Run the selected checks"]
    run --> clean{Findings?}
    clean -->|"none"| exit0["exit 0, 'clean'"]
    clean -->|"some"| exit1["print each finding, exit 1"]
```

The three checks see the same file list and each returns findings; `cli.py` sorts them by path, line,
column, check and message, so two runs over one tree print the same report.

## The Stop Hook

`blusher hook` reads the event on stdin, takes its `cwd` as the root, and stays silent unless the
project opted in with a `[tool.blusher]` table. It writes one file under the system temp folder,
named by the hash of the root, holding the signature of the findings it last blocked on.

```mermaid
stateDiagram-v2
    [*] --> Clean: no findings
    Clean --> Clean: every stop, state file removed
    Clean --> Blocked: findings, new signature
    Blocked --> Warned: same signature
    Warned --> Warned: same signature, or stop_hook_active
    Blocked --> Blocked: signature changed
    Warned --> Blocked: signature changed
    Blocked --> Clean: findings fixed
    Warned --> Clean: findings fixed
```

A block puts `{"decision": "block", "reason": ...}` on stdout; a warning puts `{"systemMessage": ...}`.
Either way the process exits 0: a hook with a non-zero exit reports itself as broken, not as a finding.

The bridge the DSH bundle uses always sends `stop_hook_active: false`, so the cap cannot rely on the
host. It does not need to: the signature file is the cap. That is why this hook needs no dispatcher: the signature
file is the cap, and a second one would be a second rule to keep true.

## The Checks

| Check | Rules |
|---|---|
| `format` | trailing whitespace, tab indentation, CRLF, more than two blank lines in a row, exactly one final newline |
| `style` | module docstring, type hints on every parameter and return, blank line before `elif`/`else`/`except`/`finally`, the configured line length, comment and docstring paragraphs end in `. ? !`, module constants above the functions, at most six statements in a row without a blank line |
| `names` | functions are `snake_case`, classes are `CapWords`, no known abbreviation and no one-letter name, no bound name hides a builtin, module constants may be `UPPER_SNAKE_CASE` |

A file that cannot be read or parsed is a finding of the check that needed it, never a silent skip. The
checks read Python files only; the product makes no claim about other languages in v0.

## Configuration

`[tool.blusher]` lives in a `pyproject.toml`, found by walking up from the target. The nearest table is
used whole: no key is merged from a file farther up, because a merge is how a policy becomes a second
implementation of resolution. `line-length`, `exclude` and `checks` are the keys; anything else is an
error, and so is a value of the wrong type.

## Packaging

`plugin.json`, `marketplace.json` and `blusher.__version__` name the same version; `hooks/hooks.json`
points at `scripts/check.py` through `${CLAUDE_PLUGIN_ROOT}`; the `dsh/` bundle names the same version
and runs `python3 -m blusher hook`. The wheel ships `src/blusher/` and nothing from `tools/`.
