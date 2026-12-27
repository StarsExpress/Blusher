# Configuration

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

## Overrides

`[[tool.blusher.overrides]]` switches individual rules off for a glob, without removing the path:

```toml
[[tool.blusher.overrides]]
path = "tests/**"
ignore = ["type-hints", "abbreviation", "constants-above-functions", "statement-wall"]
```

An `exclude` pattern that matches a bare file name applies at any depth. The path it is matched
against is relative to the folder being walked for `blusher check`, and to the folder of the
`pyproject.toml` for the Stop hook's changed files. A file named directly is checked anyway.

`path` is matched against the path relative to the folder of the `pyproject.toml` that carries the
table, so a pattern means the same thing whichever folder is the target. Every matching entry
contributes its ids (a union), and `exclude` still removes a path entirely. An unknown id, an unknown
key, a missing `path` or `ignore` is an error: a rule switched off by a typo must not look like a clean
file.

## Rule ids

A finding names its check and its rule, `[style:type-hints]`, and an override names the same ids.

| Check | Rule ids |
|---|---|
| `format` | `trailing-whitespace`, `tab-indentation`, `crlf-line-ending`, `blank-line-run`, `final-newline` |
| `style` | `module-docstring`, `type-hints`, `blank-before-branch`, `line-length`, `comment-period`, `docstring-period`, `constants-above-functions`, `statement-wall`, `blank-after-nested` |
| `names` | `snake-case`, `cap-words`, `abbreviation`, `builtin-shadow`, `dataframe-name` (opt-in) |

A file that cannot be read or parsed reports `unreadable` or `syntax`; an override may ignore those too.

## Checks

The box at the top of the README lists the rules Ruff and Black don't cover.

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

## DataFrame names (opt-in)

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
