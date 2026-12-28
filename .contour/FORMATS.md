# Formats

Worked examples of this repository's version-control shapes. `.contour/policy.toml` is the authority;
this page shows a person what the policy looks like when written out. The `contour` skill reads both,
and this file wins over the examples that ship with the skill.

## A landing commit

A pull request lands as one squashed commit: the subject is the pull-request title and the body is the
pull-request body. So the text a reviewer already read before pressing Merge is exactly what lands —
there is no separate landing message to keep in sync.

```text
chore: adopted squash merges.

### Summary
A pull request now lands as one commit, so the trunk reads as a list of changes rather than a list of
merges.

### Changes
- `merges.method = "squash"`.
- `.contour/FORMATS.md` shows the squash body instead of a merge message.

### Verification
`contour check` — no violations.
```

## A pull request

The title and the body are separate pieces, and Contour 1.5.0 documents them that way: the title is
the first line of the message file, one blank line follows, and the body starts at its first section
heading. `contour check --message <file> --as pr` reads that one file. In CI the file is built from the
real pull-request title and body, so the check sees what GitHub sees; on the command line, submit line
1 as the title and everything after the blank line as the body.

Title:

```text
feat: exempted `visit_` methods from `names`.
```

`prs.title = "conventional"`, so the type is one of `branch.types` and the summary is one sentence;
`add_period.pr_title` supplies the period. Because the landing is a squash, this title is also the
subject the trunk will carry: the commits on `dev` stay free, but the one that lands does not.

Body:

```markdown
### Summary
`names` now exempts `visit_` methods, so a NodeVisitor subclass stops reporting.

### Changes
- Added the exemption and its rule id to the shipped list.
- One test per accepted shape in `tests/test_names.py`.

### Verification
`python3 -m tools.check_code_style && python3 -m pytest -q` — every test passed.
```

The three headings are `prs.body_sections`, in that order. Extra headings are allowed; the three must
carry text, because a section counts only once something follows it. The heading level is not judged —
`##` and `###` both pass `contour check` — so this page uses `###` to nest the example under its own
heading.

There is no `Caveats` heading: this repository's changes are style and naming rules, where "what could
go wrong" is the finding the rule reports, not a risk of shipping. When something genuinely was not
checked — a real Claude Code session, a DSH session after a profile change, a Windows path — say it in
`### Verification` rather than inventing a section for it.
