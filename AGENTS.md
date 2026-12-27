# AGENTS.md

Guidance for agent sessions in this repository. Keep it short: the detail lives in `runbook/`.

## What This Is

Blusher checks the appearance of a repository — formatting, style and naming — as a CLI and a Stop
hook. The shipped product is `src/blusher/`; `tools/` is development tooling and never ships.

## Read This First

`runbook/INVARIANTS.md`, in full, before any task. It holds the working rules and the rules that must
stay true. Read it again after every compaction: a summary of an earlier conversation is not a
substitute, and a rule recalled from memory may be incomplete.

Then `runbook/README.md` routes you to the file for the task at hand.

## Working On Something

Work moves in one direction: discuss it in `runbook/discussions/`, the owner decides and moves the file
into `runbook/next_steps/`, then implement only that file (the one exception, addressing a pull-request review, is in
`runbook/INVARIANTS.md`). Never act on a `discussions/` file. When the
owner confirms the work is done, delete the plan file in the same turn.

## Commands

`runbook/COMMANDS.md`.

## Done Means

`python3 -m tools.check_code_style && python3 -m pytest -q`, over the whole repository. The repository's
own Stop hooks run both, and a new test script without its page in `runbook/tests/` fails the second.
