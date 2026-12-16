# TEST_STYLE — the style check

Add tests here when: you add or change a rule in `checks/style.py`.

Each test writes one snippet to a temporary folder and asks `run` for its messages, so the test proves
the rule fires through the same path a project uses. A clean module must stay at zero messages.
`blank-after-nested` has its own tests: a block followed by another block, by a simple statement,
by a comment only, a nested definition, module level (not checked), and a block at the end of its
block (nothing follows).
