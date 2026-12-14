# TEST_FORMAT — the whitespace check

Add tests here when: you add a whitespace rule, or change what counts as a clean file.

The check is pure over one file's text, so the tests call `check_text` directly and compare the message
list. The unreadable-file case goes through `run` and needs a real missing path.
