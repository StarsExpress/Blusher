# dsh — Blusher's hooks, for DeepSeek Harness sessions

DeepSeek Harness does not read `~/.claude/settings.json`, so the hook in `hooks/` would never fire in a
DSH session. This folder is a DSH bundle that runs the same hook through
[`@deepseek-ai/dsh-hooks-claude-code`](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-claude-code/README.md).

| File | What it is |
|---|---|
| `lib/index.js` | the bundle entry: mounts the bridge with the `hooks.json` next to it |
| `hooks.json` | the two events, running `python3 -m blusher hook` and `python3 -m blusher hook --mark` |
| `package.json` | the bundle manifest; declares the bridge and the protocol as dependencies |
| `cordis.patch.yml` | the row to insert, with no path in it — see below |

## Install

From a pinned tag or commit, without cloning:

> [!WARNING]
> The bundle needs DeepSeek Harness 0.3.0-rc.1. The `v1.1.0` tag carries the bridge for 0.2.2-rc.5,
> which 0.3.0-rc.1 refuses: on that version, install a commit that pins the 0.3.0-rc.1 bridge.

```bash
# A tag, easy to read.
dsh plugin --profile web add "git+https://github.com/StarsExpress/Blusher.git#v1.1.0&path:/dsh"

# A commit hash, which cannot move.
dsh plugin --profile web add "git+https://github.com/StarsExpress/Blusher.git#<full-40-character-sha>&path:/dsh"
```

Then install it from the profile's Plugins page, or let `plugin_manager` do it. The bridge reads its hook
config once when the plugin loads, so a reinstall (or a DSH restart) is what makes an edited `hooks.json`
take effect.

The `blusher` package must be importable by the `python3` the hook runs: install it for that interpreter,
the same as for the Claude Code hook.

## Why The Patch Has No Path In It

The bridge reads `configPath` with `readFileSync`, so it needs an absolute path before any hook runs.
`lib/index.js` computes that path from its own location — `new URL('../hooks.json', import.meta.url)` —
which is why the patch can be a portable row and why the bundle can be installed from git. `projectDir`
is left unset on purpose: the bridge then uses the session's workspace, so the hook checks the repository
the agent is working in rather than the one that built the bundle.

## The One Deliberate Difference From Claude Code

The bridge always reports `stop_hook_active: false`, so it cannot tell a second Stop from a first. The
cap that prevents a permanent block lives in the hook itself: `blusher hook` remembers the signature of
the last findings it blocked on, blocks a different set once, and only warns while the set is unchanged.
Counting exit codes would not work here, because the hook always exits 0 and puts its decision in JSON.
