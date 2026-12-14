# dsh — Blusher's Stop hook, for DeepSeek Harness sessions

DeepSeek Harness does not read `~/.claude/settings.json`, so the hook in `hooks/` would never fire in a
DSH session. This folder is a DSH bundle that runs the same hook through
[`@deepseek-ai/dsh-hooks-claude-code`](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-claude-code/README.md).

| File | Tracked? | What it is |
|---|---|---|
| `hooks.json` | yes | the Stop event, running `python3 -m blusher hook` |
| `package.json` | yes | the bundle manifest; declares the bridge and the protocol as dependencies |
| `cordis.patch.example.yml` | yes | the row to insert, with placeholders |
| `cordis.patch.yml` | no | the same row with absolute paths, which is what the bundle reads |

## Install

```bash
cd dsh
cp -n cordis.patch.example.yml cordis.patch.yml   # then replace the two placeholders
pnpm pack --pack-destination dist
```

Then, in DSH: `plugin_manager` `install_bundle` the tarball in `dist/`. The hook config is read once
when the plugin loads, so a reinstall (or a DSH restart) is what makes an edited `hooks.json` take
effect.

The `blusher` package must be importable by the `python3` the hook runs: install it for that
interpreter, the same as for the Claude Code hook.

## The One Deliberate Difference From Claude Code

The bridge always reports `stop_hook_active: false`, so it cannot tell a second Stop from a first. The
cap that prevents a permanent block lives in the hook itself: `blusher hook` remembers the signature of
the last findings it blocked on, blocks a different set once, and only warns while the set is unchanged.
Counting exit codes would not work here, because the hook always exits 0 and puts its decision in JSON.
