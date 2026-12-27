# TEST_CLI — the command

Add tests here when: you change the argument parser, an exit code, the selection of checks, or the
shape of the report.

The three exit codes are the contract: 0 clean, 1 findings, 2 did not run. A missing path, a folder
with no Python files, a non-`.py` file target and a broken table are all 2, and each test says which
message a person should see. A file target is checked as that one file, so the tests also pin that a
broken sibling is not reported and that `exclude` does not skip a file the caller named. `--content`
tests drive stdin through a fake with a `buffer`, so the UTF-8 path is the same one a shell uses.
A file that is not UTF-8 is pinned to an `unreadable` finding, never a traceback.
