<p align="center">
  <img src="assets/logo.svg" alt="A rose-gold Blusher compact with four pans: Python, format, style and names." width="240">
</p>

# Blusher: Save Context by Enforcing Clear Python Code

[![DeepSeek Harness](https://img.shields.io/badge/DeepSeek%20Harness-plugin-5364F0?logo=deepseek&logoColor=white&labelColor=1F2328&style=plastic)](#deepseek-harness)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=claude&logoColor=white&labelColor=1F2328&style=plastic)](#claude-code)
[![AGENTS.md](https://img.shields.io/badge/AGENTS.md-friendly-2EA043?labelColor=1F2328&style=plastic)](#agentsmd)
[![CI](https://img.shields.io/github/actions/workflow/status/StarsExpress/Blusher/ci.yml?branch=main&style=plastic)](https://github.com/StarsExpress/Blusher/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776AB&style=plastic)](https://www.python.org)
[![Version](https://img.shields.io/badge/version-1.1.0-blue&style=plastic)](https://github.com/StarsExpress/Blusher/releases)

<!-- The version badge moves with blusher/__init__.py's __version__. -->

Blusher is a **standalone product**: it imports no other checker, shares no engine with one, and reads no other tool's policy file.

**What *"appearance"* means to Blusher — beyond line length and organized parentheses:**
- Style:
  - Declared type hints on every signature, **avoiding repeated guesses.**
  - Parallel blocks/branches don't overwhelm readers.
- Format: no invisible noise — trailing whitespace, tabs, stray line endings.
- Naming: interpretability isn't sacrificed to **over-abbreviation that forces guesses.**

**Repeated guesses waste context.**

> **Verified with:** Claude Code 2.1.352 on 2026-12-18 and DeepSeek Harness 0.3.0-rc.1 on 2026-12-29,
> in real sessions outside this checkout. Running beside a second Stop gate is simulation-only; see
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

The package carries the checks, and every route needs it. A plugin adds the wiring.

> [!IMPORTANT]
> A plugin registers hooks and writes nothing into a repository. It does not decide what to check:
> that is `[tool.blusher]` in the project's `pyproject.toml`, and a folder without the table is left
> alone. In the Claude Code plugin route, a missing package is reported in a `systemMessage` and
> the hook exits 0 instead of blocking, because a missing installation is not a finding. The DSH
> route runs `python3 -m blusher hook` directly, so without the package Python itself errors out.

### Python package

Blusher is not on PyPI. Install a tag, so the checks change only when you decide they should:

```bash
pip install "blusher @ git+https://github.com/StarsExpress/Blusher@v1.1.0"
```

On Python 3.10 the `tomli` dependency is installed for you.
For a first look without choosing a version, leave the tag off:

```bash
pip install "blusher @ git+https://github.com/StarsExpress/Blusher"
```

> [!WARNING]
> The versionless form installs whatever `main` is at that moment, so never keep it in a project: a new
> rule can one day block code you already shipped. To move to a newer `main`, add `--upgrade`, because
> pip treats an installed direct reference as satisfied.

### Claude Code

The `/check` command and the hooks, through the marketplace manifest at the repository root. Type these
inside Claude Code, not in a shell:

```
/plugin marketplace add StarsExpress/Blusher
/plugin install blusher@blusher
```

### DeepSeek Harness

The same hooks through the bundle in `dsh/`, without cloning. Pin a tag (easy to read) or a commit
(cannot move):

> [!WARNING]
> The bundle needs DeepSeek Harness 0.3.0-rc.1. The `v1.1.0` tag carries the bridge for 0.2.2-rc.5,
> which 0.3.0-rc.1 refuses: on that version, install a commit that pins the 0.3.0-rc.1 bridge.

```bash
# A tag, easy to read.
dsh plugin --profile web add "git+https://github.com/StarsExpress/Blusher.git#v1.1.0&path:/dsh"

# A commit hash, which cannot move.
dsh plugin --profile web add "git+https://github.com/StarsExpress/Blusher.git#<full-40-character-sha>&path:/dsh"
```

Then install the plugin from the profile's Plugins page, or let `plugin_manager` do it;
`dsh/README.md` has the detail.

pnpm reads `dsh/` from its own store, so `git` must be on `PATH`, but no clone and no `cd` is needed,
and nothing is written into the repository you are working in.

### AGENTS.md

The package only, with the agent asked to run the checks. Install the [package](#python-package), then
paste into your project's `AGENTS.md`:

```markdown
## Appearance Check

After editing Python files, run `blusher check <file>` once for each edited file and fix every finding.
Skip paths that `[tool.blusher]` excludes, because a file named directly is checked anyway.
Exit code 2 means the check did not run, not that the code is clean.
```

This route is an instruction the agent is asked to follow. It has no hook to block a turn, unlike the
two plugins.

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

Settings live in `[tool.blusher]` in `pyproject.toml`. Walking up from the checked path, Blusher takes the
nearest table whole:

```toml
[tool.blusher]
line-length = 100
exclude = ["tests/fixtures", "migrations"]
checks = ["format", "style", "names"]
```

Every key and default, per-rule overrides, the full rule-id list, the rules each check runs, the
opt-in `dataframe-name` rule and the stability table are in [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## Hooks

Two hooks: a `PostToolUse` hook marks the Python file a write touched, and the `Stop` hook checks the
files the session wrote, so a legacy repository is not blocked on findings nobody touched. It blocks
once per distinct set of findings, warns while the set is unchanged, and acts only where the project
opted in with `[tool.blusher]`.

Host wiring for Claude Code and DeepSeek Harness, `post-write-feedback`, `hook-scope` and the block
cap are in [docs/HOOKS.md](docs/HOOKS.md).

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

## Development

```bash
python -m tools.check_code_style   # Repository's own house style.
python -m pytest -q                # Whole suite.
```

Both run in CI, suite also on Python 3.10–3.14, and wheel is built on every push and on every pull request. Workflow of this repository lives in `runbook/`; `AGENTS.md` is the entry point.

## Layout

| Path | What it is |
|---|---|
| `src/blusher/` | Product: CLI, config, the three checks, the hook |
| `hooks/`, `scripts/`, `commands/`, `.claude-plugin/` | Claude Code plugin |
| `dsh/` | DeepSeek Harness bundle |
| `docs/` | Reference: configuration, rule ids and hooks |
| `tools/` | Development tooling; never ships |
| `tests/`, `runbook/` | Suite, and how this repository works |

## License

[MIT.](LICENSE)
