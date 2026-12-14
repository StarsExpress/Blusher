# TEST_HOOK — the Stop decision

Add tests here when: you change what the hook blocks, warns about or remembers.

The state folder is per-test through `BLUSHER_HOOK_STATE_DIR`. Every test drives `run_hook` with an
event on stdin, so the JSON the host reads is the same JSON the test asserts on. The always-zero exit
code is tested through `main`.
