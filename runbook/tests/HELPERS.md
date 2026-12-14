# HELPERS — the shared builders

Add tests here when: you need a project folder, a file or a `pyproject.toml` and the test is not about
that builder itself.

`write_project(folder, files, config)` writes the table and the named files, and returns the folder.
`CLEAN_MODULE` is a module that passes all three checks; start from it and break one thing.
