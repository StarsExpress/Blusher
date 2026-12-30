# Commands

> **Load when:** you are about to install, test, check style, run the checks or pack the hooks, and
> want the command that is worth running rather than the first one that works.

Run everything from the repository root unless a command says otherwise.

## The Gate

```bash
python3 -m tools.check_code_style && python3 -m pytest -q
```

This is what "done" means and what the repository's own Stop hook runs. The style tool accepts
`--update-baseline` for accepting a violation; do not use it, the baseline stays `{}`.

## The Product, From The Source Tree

```bash
PYTHONPATH=src python3 -m blusher check .
PYTHONPATH=src python3 -m blusher check src/blusher/cli.py --style
PYTHONPATH=src python3 -m blusher check --content --path src/blusher/cli.py < /tmp/edit.py
```

Blusher checks Blusher's own `[tool.blusher]` table this way; a finding is a bug in either the code or
the rules, never a reason to exclude a folder. The one exception is `experiments`, for the root
`experiments/` folder, which holds deliberately messy code; DECISIONS row 43 says how far it reaches.

## Install For A Hook

A user installs the plugin and the package as the README's "Dual Install" describes. This section is
the development install, from the checkout:

```bash
python3 -m pip install -e ".[test]"
blusher check .
```

The hook runs whatever `python3` its host starts, so install into that interpreter, or point
`hooks/hooks.json` at a venv's Python.

## The Claude Code Plugin

```bash
claude plugin marketplace add .
claude plugin install blusher@blusher
```

The wiring is `hooks/hooks.json` (Stop → `scripts/check.py`) and `commands/check.md` (`/check`). A
missing package is reported as a `systemMessage`, never as a block.

## The DSH Bundle

```bash
dsh plugin --profile web add "git+https://github.com/StarsExpress/Blusher.git#v1.1.1&path:/dsh"
```

The bundle's patch carries no path: `dsh/lib/index.js` resolves `hooks.json` from its own install
location, so a pinned tag or commit is enough and nothing is written into the repository being worked
on. The bridge reads its hook config once at load, so reinstall the bundle after editing
`dsh/hooks.json`.

A directory install links the package, and a linked package cannot see the bridge it depends on; to test
the working tree, pack it first and install the tarball:

```bash
rm -f dsh/dist/blusher-dsh-plugin-blusher-*.tgz        # a stale tarball would match the glob too
(cd dsh && pnpm pack --pack-destination dist)          # the subshell keeps the shell at the root
dsh plugin --profile web add ./dsh/dist/blusher-dsh-plugin-blusher-*.tgz
```

## Version Control

```bash
contour check                          # the policy file is valid
contour check --current                # the branch and HEAD commit against it
contour check --new                    # the commits this branch has and main lacks
contour check --branch dev             # one branch name
contour check --sync                   # a long-lived branch may fast-forward to main
contour show                           # the policy with the defaults resolved
```

`.contour/policy.toml` is the authority; `.contour/FORMATS.md` holds the worked examples. The skill is
installed globally, so a fresh session has it without anything vendored here. CI runs the same checks
in its own `contour` job — its own because Contour needs Python 3.11+ and the test matrix starts at
3.10. `--strict` is the tightening step: leave it off until the repository is clean.

Every `contour check` run also prints one line on stderr naming the skill version it expects. That line
is a notice, not a finding: the exit code, `--strict` and `--json` are unchanged. The loaded skill
carries its own `Contour skill version` line, compares the two and stops to ask before acting on a
policy it might predate. Nothing is vendored here, so when it fires the plugin pin is the only thing to
move: the `@contour/dsh-plugin-contour` entry in the DSH profile's `package.json`
(`~/.dsh/profiles/<profile>/package.json`) for a DSH session, or `claude plugin update contour@contour`
for a Claude Code one, which keeps its own record in `~/.claude/plugins/installed_plugins.json` rather
than a pin to edit by hand.

A squash landing cannot be fast-forwarded, so `sync.after_merge = "reset"` and the catch-up is:

```bash
git fetch origin
git switch dev
git reset --hard origin/main
git push --force-with-lease origin dev
contour check --sync
```

Run it right after merging a pull request, before the next one. The commits it replaces are already in
the squash commit; `git reflog` and the closed pull request still hold them.

## The Icon

`.claude-plugin/icon.png` is the Blusher palette mark, committed as-is: a square PNG from 512 to 2048
pixels, under 2 MB, on a transparent background. `tests/test_plugin_packaging.py` enforces those
limits, because the plugin directory rejects the file otherwise.

## The Wheel

```bash
python3 -m build
python3 -m twine check dist/*
python3 -m zipfile -l dist/*.whl | grep blusher/
```

The wheel carries `src/blusher/` and never `tools/`; CI checks both.
