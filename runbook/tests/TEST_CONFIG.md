# TEST_CONFIG — the `[tool.blusher]` table

Add tests here when: you change discovery, validation, a key, or a default.

One test per way a table can be wrong (an unknown key, a wrong type, an unknown check name, a table
that is not a table, broken TOML), plus the two discovery rules: the nearest table wins, and no table
means the defaults.
