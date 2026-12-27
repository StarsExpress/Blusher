# TEST_CONFIG — the `[tool.blusher]` table

Add tests here when: you change discovery, validation, a key, or a default.

One test per way a table can be wrong (an unknown key, a wrong type, an unknown check name, a table
that is not a table, broken TOML, and an override that is missing its path or names an unknown rule),
plus `hook-scope`, `extra-rules`, `dataframe-factories`, `allowed-short-names` and `post-write-feedback`
validation, plus
the discovery rules: the nearest table wins, no table
means the defaults, and a relative start path is made absolute, without
following links, so discovery walks up to the root; a `..` after a link follows the filesystem. A file that is not UTF-8 is an error. A v0.1.0 table
with no `overrides` must keep working.
