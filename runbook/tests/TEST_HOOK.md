# TEST_HOOK — the Stop decision

Add tests here when: you change what the hook marks, blocks, warns about or remembers.

The state folder is per-test through `BLUSHER_HOOK_STATE_DIR`. Every test drives `run_hook` with an
event on stdin, so the JSON the host reads is the same JSON the test asserts on. `mark()` feeds a
`PostToolUse` event, because the default scope checks only the marked files: a test that writes a file
without marking it is testing the silence, not the check. The cap, its reset after a clean stop, the
ignored `stop_hook_active`, the excluded marked file and the subdirectory stop each have a test.
