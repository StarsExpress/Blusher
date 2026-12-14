# TEST_STYLE — the style check

Add tests here when: you add or change a rule in `checks/style.py`.

Each test writes one snippet to a temporary folder and asks `run` for its messages, so the test proves
the rule fires through the same path a project uses. A clean module must stay at zero messages.
