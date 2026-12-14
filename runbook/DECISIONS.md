# Decisions

> **Load when:** you are about to change behavior and want to know whether it was decided or is an
> accident.

Each row is a decision with its reason. A row that looks wrong and is intentional says so; a row that
is missing means the behavior was never weighed and should be discussed before it changes.

| # | Decision | Why |
|---|---|---|
| 1 | Blusher is its own product: no import of, dependency on, or shared schema with another checker. | Blusher checks appearance, and a shared engine would tie two release cadences and two vocabularies together for no gain. A project that wants another checker installs both; neither has to know the other exists. |
| 2 | Configuration is `[tool.blusher]` in `pyproject.toml`, not a `.blusher.toml` of its own. | A Python project already has a `pyproject.toml`; a second file is one more path to discover, exclude and document. A project that prefers a separate file is not a reason to ship two discovery rules. |
| 3 | The nearest table wins whole; keys are never merged from a table farther up. | Key-by-key merging is how a policy becomes a second implementation of resolution, with a nearest-wins rule nobody can predict. One table, used whole, is a rule a person can hold in their head. |
| 4 | `style` ships in v0 with the rules seeded from the dev-ops house style. | The rules exist, are tested by the repository that grew them, and are the reason Blusher exists. Shipping `format` and `names` alone would leave the product half of its promise. The rules are Blusher's from now on, versioned here, not borrowed at run time. |
| 5 | The checks read Python only in v0. | All three read the syntax tree; a rule about a language the tool cannot parse would be a promise it cannot keep. A later language is a later check, not a guess at one. |
| 6 | The hook is opt-in by `[tool.blusher]`, not by the plugin being installed. | A plugin installed once for every project must not lint a repository that never asked for it. The table is the same opt-in the CLI reads, so a project that passes `blusher check` is exactly the project that gets the hook. |
| 7 | The hook keeps one signature file per repository and blocks once per distinct set of findings. | The bridge the DSH bundle uses always reports `stop_hook_active: false`, so the host cannot cap a block loop. Owning the cap in the hook makes the same behavior on both hosts, and a changed set of findings is the honest definition of "new". |
| 8 | The hook always exits 0 and puts its decision in JSON. | A hook that exits non-zero reports itself as broken; the host then shows an error instead of a finding. `decision: block` is the one channel that reaches the model on both hosts. |
| 9 | The DSH bundle has no dispatcher and no five-block cap. | A dispatcher exists in plugins whose gate is a separate script and whose host cannot cap a block. Here the state is in the hook, so the cap is the signature file; a second cap would be a second rule to keep true. |
| 10 | `tools/check_code_style.py` stays a dev tool and the product's `style` check carries its own copy of the rules. | `tools/` never ships (the wheel proves it), and the product must not import a file that is not installed. The copy is the versioned promise; the dev tool may move first and the product follows in a release. |
| 11 | The repository's own house tool relaxes four rules under `tests/`, but the product's `style` check does not. This repository's own `[tool.blusher]` excludes `tests`, because pytest's fixture names (`tmp_path`, `monkeypatch`) are not this repository's to rename. | The house tool checks test code that carries fixtures and its own rhythm; the product cannot know a project's test conventions, and a rule that demands a fixture be renamed in every project would be wrong. The exclusion is config, not a hidden carve-out. |
| 12 | The icon is drawn by a standard-library script, not committed as an opaque asset. | A PNG whose generator is in the repository can be rebuilt at another size and reviewed as geometry; a binary blob cannot. |
| 13 | A finding names its rule id, and the ids are a stable contract. | An override names a rule, so renaming one silently would change what a project's configuration means. The id outlives the message, and the shipped list is documented in the README. |
| 14 | A file target checks exactly that file, and `exclude` does not skip a file the caller named. | A named file is a deliberate act, not a walk; skipping it would answer a question the caller did not ask. `exclude` exists to keep a folder walk quiet, not to override an explicit request. |
| 15 | `--content` writes nothing and reaches configuration the way a file at `--path` would. | A write hook judges text that is not on disk yet; writing a temporary file would change the thing under test and race the editor. |
| 16 | Override patterns are relative to the folder of the `pyproject.toml` that carries them. | A pattern must mean the same thing whether the target is the repository or a subfolder. Relative to the target, `tests/**` would silently change scope when `blusher check tests` runs. |
