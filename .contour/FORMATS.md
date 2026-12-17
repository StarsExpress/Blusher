# Formats

Worked examples of this repository's version-control shapes. `.contour/policy.toml` is the authority;
this page shows a person what the policy looks like when written out. The `contour` skill reads both,
and this file wins over the examples that ship with the skill.

## A landing message

A merge commit is `Merged PR #<n> into <target>.`, then a body with one labelled section, `What:` —
that is `merges.message_body_required`.

```text
Merged PR #12 into main.

What:
- Added `blank-line-after-block` to the `style` check and its rule id.
- Documented the override table in the README.
```

`What:` lists what the branch changed, so the merge commit reads on its own in `git log`. There is no
`Why now:`: the branch history already carries the why, and a Blusher change carries no risk the commit
does not state.

Run `contour check --message <file> --as merge` to judge a draft before merging.

## A pull-request title

```text
feat: exempted `visit_` methods from `names`.
```

`prs.title = "conventional"`, so the type is one of `branch.types` and the summary is one sentence;
`add_period.pr_title` supplies the period. The commit underneath is still free — `contour check` judges
the title with `--as pr` and the message with `--as commit`, and the two do not have to agree.

## A pull request

The three headings are `prs.body_sections`, in that order. Extra headings are allowed; the three must
carry text, because a section counts only once something follows it. The heading level is not judged —
`##` and `###` both pass `contour check` — so this page uses `###` to nest the example under its own
heading.

```markdown
### Summary
`names` now exempts `visit_` methods, so a NodeVisitor subclass stops reporting.

### Changes
- Added the exemption and its rule id to the shipped list.
- One test per accepted shape in `tests/test_names.py`.

### Verification
`python3 -m tools.check_code_style && python3 -m pytest -q` — every test passed.
```

There is no `Caveats` heading: this repository's changes are style and naming rules, where "what could
go wrong" is the finding the rule reports, not a risk of shipping. When something genuinely was not
checked — a real Claude Code session, a DSH session after a profile change, a Windows path — say it in
`### Verification` rather than inventing a section for it.
