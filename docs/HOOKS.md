# Hooks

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

## Claude Code

Install it from "Dual Install" in the README; the plugin registers the `PostToolUse` marker, the
Stop hook and `/check`. A project that prefers its own settings can copy `scripts/check.py` to
`.claude/check.py`, then merge the `hooks` object of `hooks/hooks.json` into
`.claude/settings.json`, replacing `${CLAUDE_PLUGIN_ROOT}/scripts/check.py` with
`${CLAUDE_PROJECT_DIR}/.claude/check.py`. `scripts/check.py` is a thin launcher: it imports
`blusher` and says so in a `systemMessage` when the package is missing, so a plugin without its
package never blocks a session.

## DeepSeek Harness

`dsh/` is a DSH bundle that runs the same hook through
[`@deepseek-ai/dsh-hooks-claude-code`](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-claude-code/README.md).
`dsh/README.md` has the two-step install. The bundle registers `PostToolUse` and `Stop`; the bridge
always reports `stop_hook_active: false`, which the hook ignores anyway, because the signature file and
the session cap are its own.
