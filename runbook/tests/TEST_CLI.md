# TEST_CLI — the command

Add tests here when: you change the argument parser, an exit code, the selection of checks, or the
shape of the report.

The three exit codes are the contract: 0 clean, 1 findings, 2 did not run. A missing path and a broken
table are both 2, and each test says which message a person should see.
