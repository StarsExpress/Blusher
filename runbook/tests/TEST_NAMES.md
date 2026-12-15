# TEST_NAMES — the names check

Add tests here when: you add or change a naming rule.

The rules are about the shape of a name, not the meaning of the code: snake_case functions, CapWords
classes, no abbreviation, no builtin shadowing, and `UPPER_SNAKE_CASE` allowed for module constants.
Framework names (unittest's lifecycle, `visit_` + CapWords) and the conventional single letters have
their own tests, because a rule that fires on them is a rule a project turns off.
The optional `dataframe-name` rule has its own tests: off without `extra-rules`, on with it, the
`sheet_name=None` exemption, a custom factory, and bare `df`. The allowlist and the class-body
exemption are tested here too, because both change what the same rule reports.
