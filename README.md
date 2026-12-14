# 🔮Blusher: Code Style/Format/Names Regulator

[![CI](https://github.com/StarsExpress/Blusher/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/StarsExpress/Blusher/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776AB)](https://www.python.org)
[![Version](https://img.shields.io/badge/version-0.1.0-blue)](https://github.com/StarsExpress/Blusher/releases)

<!-- The version badge moves with blusher/__init__.py's __version__. -->

Appearance checks for a repository — formatting, style and naming — as a CLI and a Stop hook.

Blusher is a standalone product: it imports no other checker, shares no engine with one, and reads no
other tool's policy file. A project's appearance is its whole concern, and it runs beside whatever else
that project uses without knowing about it.

## Dual Install

**As Claude Code plugin** — this carries the wiring, the `/check` command and the `Stop` hook:

```
/plugin install blusher --marketplace StarsExpress/Blusher
```

**As Python package** — this carries the checks the plugin calls, pinned to a tag:

```bash
pip install "blusher @ git+https://github.com/StarsExpress/Blusher@v0.1.0"
```

> [!IMPORTANT]
> The plugin is the wiring; the package is the checks. Install both. Without the package the hook says
> so in a `systemMessage` and exits 0 instead of blocking, because a missing installation is not a
> finding.

To try the package without choosing a version, leave the `@v0.1.0` off; pip then installs the tip of
the default branch. Run it again with `--upgrade` to move to a newer tip, because pip treats an
installed direct reference as satisfied:

```bash
pip install "blusher @ git+https://github.com/StarsExpress/Blusher"
```

> [!NOTE]
> Blusher is not on PyPI. The tagged form is the one to keep in a project, so the checks change only
> when you decide they should.

`tomllib` is in the standard library from Python 3.11; on 3.10 the `tomli` dependency is installed for
you.

> [!WARNING]
> The versionless form installs whatever `main` is at that moment. It is for a first look, never for a
> project: a checker that moves under you cannot be reasoned about, and a project that silently picks
> up a new rule will one day block on code it already shipped.

## Use

From a project root:

```bash
blusher check .
blusher check src --style --names
```

The command prints one line per finding, then a summary:

```text
src/app.py:12:5: [style] `run` has no return type hint
src/app.py:30:1: [format] remove the trailing whitespace
blusher: 2 finding(s) in 9 file(s) checked
```

| Exit code | Meaning |
|---|---|
| 0 | clean |
| 1 | findings |
| 2 | the checks could not run: no such path, or a `[tool.blusher]` table that cannot be used |

Exit code 2 is not a clean result. A finding names its file, line, column and the check that found it.

## Configure

Settings live in `[tool.blusher]` in `pyproject.toml`. Blusher uses the nearest table it finds walking
up from the path it checks, and uses that table whole; it does not merge keys from a table farther up.

```toml
[tool.blusher]
line-length = 100
exclude = ["tests/fixtures", "migrations"]
checks = ["format", "style", "names"]
```

| Key | Default | Meaning |
|---|---|---|
| `line-length` | 100 | The longest line `style` accepts |
| `exclude` | `[]` | Glob patterns, matched against the path and its file name |
| `checks` | all three | Which checks `blusher check` and the hook run when no flag is given |

An unknown key, an unknown check name, a value of the wrong type or broken TOML is an error, not a
silent default.

## The Checks

`format` — what a formatter would have removed:

- trailing whitespace on a line
- indentation with tabs
- CRLF line endings
- more than two blank lines in a row
- a file that does not end in exactly one newline

`style` — the rules a formatter cannot see:

- a module docstring
- a type hint on every parameter and return
- a blank line before `elif`, `else`, `except` and `finally`
- the configured line length
- a comment block and every docstring paragraph end in `.`, `?` or `!`
- module constants above the functions
- at most six statements in a row without a blank line

`names`:

- functions are `snake_case`
- classes are `CapWords`
- no one-letter name and no known abbreviation (`cfg`, `ctx`, `err`, `msg`, `tmp`, `val`, …)
- a bound name does not hide a builtin
- module constants may be `UPPER_SNAKE_CASE`

All three read Python files only. A file that cannot be read or parsed is reported, never skipped.

## Hooks

The Stop hook runs the configured checks when a session stops. It blocks **once per distinct set of
findings**, then only warns while the same set is still there, so a check a session cannot satisfy
cannot force another turn forever. A clean stop forgets the failure, so the next one blocks again.

The hook acts only where the project opted in: a folder whose nearest `pyproject.toml` carries
`[tool.blusher]`. A plugin installed for every project must not lint a repository that never asked for
it. It always exits 0 and puts its decision in JSON.

### Claude Code

Install it from "Dual Install" above; the plugin registers the Stop hook and `/check`. A project that
prefers its own settings can copy `hooks/hooks.json` and `scripts/check.py` into its `.claude/`
instead. `scripts/check.py` is a thin launcher: it imports `blusher` and says so in a `systemMessage`
when the package is missing, so a plugin without its package never blocks a session.

### DeepSeek Harness

`dsh/` is a DSH bundle that runs the same hook through
[`@deepseek-ai/dsh-hooks-claude-code`](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-claude-code/README.md).
`dsh/README.md` has the two-step install. The bridge always reports `stop_hook_active: false`, so the
hook owns the cap itself; no dispatcher is needed.

## Development

```bash
python -m tools.check_code_style   # Repository's own house style.
python -m pytest -q                # Whole suite.
```

Both run in CI, suite also on Python 3.10–3.14, and wheel is built on every pull request. Workflow of this repository lives in `runbook/`; `CLAUDE.md` is the entry point.

## Layout

| Path | What it is |
|---|---|
| `src/blusher/` | Product: CLI, config, the three checks, the hook |
| `hooks/`, `scripts/`, `commands/`, `.claude-plugin/` | Claude Code plugin |
| `dsh/` | DeepSeek Harness bundle |
| `tools/` | Development tooling; never ships |
| `tests/`, `runbook/` | Suite, and how this repository works |
