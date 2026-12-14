# TEST_CODE_STYLE — the house style tool

Add tests here when: you change `tools/check_code_style.py` or the baseline rules.

Every rule has one snippet that should trip it, a clean module that should trip none, and the last test
runs the tool over this repository, so new code cannot add a violation without failing the suite.
