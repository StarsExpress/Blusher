# TEST_OVERRIDES — the path-scoped ignores

Add tests here when: you change how a `[[tool.blusher.overrides]]` entry matches a path, unions its
rule ids, or reaches a target.

The tests go through the command, because the contract is about which files a glob covers: a pattern
is relative to the folder of the `pyproject.toml` that carries it, so `blusher check tests` and
`blusher check .` must agree. One test per acceptance bullet, including the rule that an explicit file
target and `--content` honor the same override.
