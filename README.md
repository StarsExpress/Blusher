<p align="center">
  <img src="assets/logo.svg" alt="A rose-gold Blusher compact with four pans: Python, format, style and names." width="240">
</p>

# Blusher: Save Context by Enforcing Clear Python Code

[![DeepSeek Harness](https://img.shields.io/badge/DeepSeek%20Harness-plugin-5364F0?logo=deepseek&logoColor=white&labelColor=1F2328&style=plastic)](#deepseek-harness)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=claude&logoColor=white&labelColor=1F2328&style=plastic)](#claude-code)
[![AGENTS.md](https://img.shields.io/badge/AGENTS.md-friendly-2EA043?labelColor=1F2328&style=plastic)](https://agents.md)
[![CI](https://img.shields.io/github/actions/workflow/status/StarsExpress/Blusher/ci.yml?branch=main&style=plastic)](https://github.com/StarsExpress/Blusher/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776AB&style=plastic)](https://www.python.org)
[![Version](https://img.shields.io/badge/version-1.1.0-blue&style=plastic)](https://github.com/StarsExpress/Blusher/releases)

<!-- The version badge moves with blusher/__init__.py's __version__. -->

Blusher is a **standalone product**: it imports no other checker, shares no engine with one, and reads no other tool's policy file. A project's appearance is its whole concern, and it runs beside whatever else that project uses without knowing about it.

**What *"appearance"* means to Blusher — beyond line length and organized parentheses:**
- Style:
  - Declared type hints on every signature, **avoiding repeated guesses.**
  - Parallel blocks/branches don't overwhelm readers.
- Format: no invisible noise — trailing whitespace, tabs, stray line endings.
- Naming: interpretability isn't sacrificed to **over-abbreviation that forces guesses.**

**Repeated guesses waste context.**

> **Verified with:** Claude Code 2.1.352 and DeepSeek Harness 0.2.2-rc.5, on 2026-12-18, in real
> sessions outside this checkout. Running beside a second Stop gate is simulation-only; see
> [Known limits](#known-limits).

> [!NOTE]
> **Blusher VS. Ruff & Black**
>
> These six rules have no equivalent in either Ruff or Black — a formatter can't express them, and no
> Ruff rule states them:
>
> | Rule | What it asks |
> |---|---|
> | `blank-before-branch` | A blank line before `elif`, `else`, `except`, `finally` |
> | `statement-wall` | No more than six statements in a row without a blank line |
> | `constants-above-functions` | A module constant above the first function or class (a constant that uses one of them is exempt) |
> | `abbreviation` | `cfg`, `tmp`, `msg` … spelled out, and one-letter names outside `i j k x y z` |
> | `comment-period` | A comment block ends in `.`, `?` or `!` |
> | `blank-after-nested` | A blank line after a nested block ends, before the next statement |
>
> On the example below, `ruff format` and Black change nothing, and `ruff check --select ALL
> --preview` reports only its own copyright-header demand; Blusher reports five findings.
>
> So Blusher *complements* Ruff:
> - Ruff — formatting and rules it already states well.
> - Blusher — whether code reads the way it should.

```python
"""Show the shape rules a formatter cannot see."""


def report(cfg: dict[str, int]) -> None:
    """Sum one entry per key."""
    # read it
    total = 0
    total += cfg["a"]
    total += cfg["b"]
    total += cfg["c"]
    total += cfg["d"]
    total += cfg["e"]
    total += cfg["f"]
    total += cfg["g"]
    if total:
        total -= 1
    else:
        total += 1


TIMEOUT = 30
```

```text
load.py:4:12: [names:abbreviation] spell `cfg` out in full
load.py:6:1: [style:comment-period] end the comment with a period
load.py:7:1: [style:statement-wall] more than 6 statements in a row; put a blank line between steps
load.py:17:1: [style:blank-before-branch] put a blank line before `else`
load.py:21:1: [style:constants-above-functions] move the constant above the functions
```

## Dual Install

The plugin carries the wiring, the package carries the checks. Install both.

**As Claude Code plugin** — the `/check` command and the hooks, through the marketplace manifest at the
repository root. Type these inside Claude Code, not in a shell:

```
/plugin marketplace add StarsExpress/Blusher
/plugin install blusher@blusher
```

**As DeepSeek Harness plugin** — the same hooks through the bundle in `dsh/`, without cloning. Pin a tag
(easy to read) or a commit (cannot move):

```bash
# A tag, easy to read.
dsh plugin --profile web add "git+https://github.com/StarsExpress/Blusher.git#v1.1.0&path:/dsh"

# A commit hash, which cannot move.
dsh plugin --profile web add "git+https://github.com/StarsExpress/Blusher.git#<full-40-character-sha>&path:/dsh"
```

pnpm reads `dsh/` from its own store, so `git` must be on `PATH`, but no clone and no `cd` is needed,
and nothing is written into the repository you are working in.

**As Python package** — the checks both plugins call, pinned to the same tag:

```bash
pip install "blusher @ git+https://github.com/StarsExpress/Blusher@v1.1.0"
```

> [!IMPORTANT]
> A plugin registers hooks and writes nothing into a repository. It does not decide what to check:
> that is `[tool.blusher]` in the project's `pyproject.toml`, and a folder without the table is left
> alone. Without the package the hook says so in a `systemMessage` and exits 0 instead of blocking,
> because a missing installation is not a finding.

To try the package without choosing a version, leave the `@v1.1.0` off; pip then installs the tip of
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
src/app.py:12:5: [style:type-hints] `run` has no return type hint
src/app.py:30:1: [format:trailing-whitespace] remove the trailing whitespace
blusher: 2 finding(s) in 9 file(s) checked
```

| Exit code | Meaning |
|---|---|
| 0 | clean |
| 1 | findings |
| 2 | the checks could not run: no such path, or a `[tool.blusher]` table that cannot be used |

Exit code 2 is not a clean result. A finding names its file, line, column, the check and the rule.

A file target is checked as that one file, even when `exclude` would skip it in a folder walk:

```bash
blusher check src/app.py
```

`--content` checks text that has not landed yet, as the file `--path` names; nothing is written:

```bash
blusher check --content --path src/app.py < /tmp/edit.py
```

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
| `hook-scope` | `"changed"` | What the Stop hook checks: the files the session wrote, or `"repository"` |
| `extra-rules` | `[]` | Opt-in rules to run: `dataframe-name` |
| `dataframe-factories` | the readers and constructors | Call names whose result is a DataFrame |
| `allowed-short-names` | `i j k x y z` | One-letter names `abbreviation` lets through; `[]` allows none |
| `post-write-feedback` | `false` | Check the file a write just touched and hand the findings back in the same turn |

An unknown key, an unknown check name, a value of the wrong type or broken TOML is an error, not a
silent default.

### Overrides

`[[tool.blusher.overrides]]` switches individual rules off for a glob, without removing the path:

```toml
[[tool.blusher.overrides]]
path = "tests/**"
ignore = ["type-hints", "abbreviation", "constants-above-functions", "statement-wall"]
```

`path` is matched against the path relative to the folder of the `pyproject.toml` that carries the
table, so a pattern means the same thing whichever folder is the target. Every matching entry
contributes its ids (a union), and `exclude` still removes a path entirely. An unknown id, an unknown
key, a missing `path` or `ignore` is an error: a rule switched off by a typo must not look like a clean
file.

### Rule ids

A finding names its check and its rule, `[style:type-hints]`, and an override names the same ids.

| Check | Rule ids |
|---|---|
| `format` | `trailing-whitespace`, `tab-indentation`, `crlf-line-ending`, `blank-line-run`, `final-newline` |
| `style` | `module-docstring`, `type-hints`, `blank-before-branch`, `line-length`, `comment-period`, `docstring-period`, `constants-above-functions`, `statement-wall`, `blank-after-nested` |
| `names` | `snake-case`, `cap-words`, `abbreviation`, `builtin-shadow`, `dataframe-name` (opt-in) |

A file that cannot be read or parsed reports `unreadable` or `syntax`; an override may ignore those too.

## Checks

The box at the top lists the rules Ruff and Black don't cover.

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
- module constants above the first function or class (a constant that uses one of them is exempt)
- a blank line after a nested block ends, before the next statement
- at most six statements in a row without a blank line

`names`:

- functions are `snake_case`
- classes are `CapWords`
- no one-letter name and no known abbreviation (`cfg`, `ctx`, `err`, `msg`, `tmp`, `val`, …), except
  the conventional `i`, `j`, `k`, `x`, `y`, `z` (`allowed-short-names` changes that list; `[]` reports
  every one-letter name)
- unittest's lifecycle methods (`setUp`, `tearDown`, …) and `visit_` + `CapWords` keep their names
- a bound name does not hide a builtin; a name bound directly in a class body is an attribute, so an
  ORM or dataclass field may be `id` or `type` without a finding
- module constants may be `UPPER_SNAKE_CASE`

### DataFrame names (opt-in)

A project that uses pandas can turn on a sixth names rule: a name bound from a DataFrame reader or
constructor ends in `_df`.

```toml
[tool.blusher]
extra-rules = ["dataframe-name"]
```

```python
stats = pd.read_excel("a.xlsx")                     # reported: `stats` should end in `_df`
df = pd.DataFrame()                                 # reported: `df` is too short
season_df = pd.read_excel("a.xlsx")                 # clean
sheets = pd.read_excel("a.xlsx", sheet_name=None)   # clean: this read returns a dict
```

The factories are `DataFrame`, `concat`, `merge` and `read_csv`/`read_excel`/`read_json`/
`read_parquet`/`read_sql`; `dataframe-factories` replaces the list. The rule is off by default because
most projects do not use pandas, and it matches the call's name rather than importing pandas.

All three read Python files only. A file that cannot be read or parsed is reported, never skipped.

## Known limits

A checker that says what it misses is trusted more than one that only lists what it does.

- `dataframe-name` matches call names only: an aliased import (`from pandas import read_csv as load`)
  is missed, and `merge`/`concat` also match unrelated calls such as `heapq.merge`.
- Tuple unpacking is not checked by `dataframe-name`.
- The hook only sees files written through the write tools; a shell redirect is not marked, and
  `blusher check .` in CI is what covers the tree.
- The hook checks whole marked files, not only the lines the agent changed.
- Python files only, and no Windows run has been recorded.
- Running next to another Stop gate (Primer, for one) is covered by simulated events only; a real
  run with both gates failing in the same turn has not been recorded.

## Stability

From 1.0.0 on, this table says what a minor version may change. Anything in the left column needs a
major version.

| Stable (changing it is 2.0.0) | Free to change in a minor or patch |
|---|---|
| Rule ids (`style:statement-wall` …) and check names | Message wording |
| `[tool.blusher]` keys and their meaning | New keys, and new rules that stay opt-in |
| Exit codes 0 / 1 / 2, and 2 never meaning clean | The order findings render in within one line |
| Hook protocol: Stop is JSON and exits 0; write feedback is stderr and exit 2 | Hook state file layout |
| `hook-scope` and `post-write-feedback` semantics | Internal modules (`blusher.hook`, `blusher.checks`) |

A rule added after 1.0.0 ships through `extra-rules` and is promoted to the default set in the next
major, so an upgrade never starts reporting on code that was clean the day before.

## Hooks

Two hooks: a `PostToolUse` hook marks the Python file a write touched, and the `Stop` hook checks the
files the session wrote. A legacy repository is therefore not blocked on findings that were there
before anyone touched it.

A project that wants to hear about a finding at the moment of the write, not at the end of the turn,
sets:

```toml
[tool.blusher]
post-write-feedback = true
```

The write hook then checks that one file and, if it has findings, prints them on stderr and exits 2.
Both hosts turn that into feedback the model sees in the same turn; a clean write prints nothing. It
honors `exclude`, the overrides and `checks`, and the file is still marked for the Stop hook, which
blocks if the finding is still there later. The key is off by default, so an existing install behaves
as before.

The Stop hook blocks **once per distinct set of findings**, then only warns while the same set is still
there, and stops blocking after five blocks without a clean stop. The cap is the backstop for an agent
that keeps editing without fixing, which would change the signature with every line shift; a clean stop
resets it, because a failure that was fixed and a failure that appears later are not the same run.

The root is the folder whose `pyproject.toml` carries the table, not the event's `cwd`: a stop from a
subdirectory is the same session as a stop from the repository root. `exclude` applies to the marked
files too, so a write under an excluded folder is not reported by the hook either.

The hook ignores the host's `stop_hook_active`: another hook blocking a turn says nothing about whether
this set was ever seen, and trusting it would let a new finding through whenever some other gate
blocked first.

The hook acts only where the project opted in: a folder whose nearest `pyproject.toml` carries
`[tool.blusher]`. A plugin installed for every project must not lint a repository that never asked for
it. It always exits 0 and puts its decision in JSON.

To check the whole repository at every stop instead of the files the session wrote:

```toml
[tool.blusher]
hook-scope = "repository"
```

### Claude Code

Install it from "Dual Install" above; the plugin registers the `PostToolUse` marker, the Stop hook
and `/check`. A project that
prefers its own settings can copy `hooks/hooks.json` and `scripts/check.py` into its `.claude/`
instead. `scripts/check.py` is a thin launcher: it imports `blusher` and says so in a `systemMessage`
when the package is missing, so a plugin without its package never blocks a session.

### DeepSeek Harness

`dsh/` is a DSH bundle that runs the same hook through
[`@deepseek-ai/dsh-hooks-claude-code`](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-claude-code/README.md).
`dsh/README.md` has the two-step install. The bundle registers `PostToolUse` and `Stop`; the bridge
always reports `stop_hook_active: false`, which the hook ignores anyway, because the signature file and
the session cap are its own.

## Development

```bash
python -m tools.check_code_style   # Repository's own house style.
python -m pytest -q                # Whole suite.
```

Both run in CI, suite also on Python 3.10–3.14, and wheel is built on every push and on every pull request. Workflow of this repository lives in `runbook/`; `CLAUDE.md` is the entry point.

## Layout

| Path | What it is |
|---|---|
| `src/blusher/` | Product: CLI, config, the three checks, the hook |
| `hooks/`, `scripts/`, `commands/`, `.claude-plugin/` | Claude Code plugin |
| `dsh/` | DeepSeek Harness bundle |
| `tools/` | Development tooling; never ships |
| `tests/`, `runbook/` | Suite, and how this repository works |

## License

[MIT.](LICENSE)
