# TEST_PIN_CHECK — the pin check the review workflow runs

Add tests here when: you change `tools/pin_check.py` or the `facts.txt` lines it prints.

`TAGS` stands in for `git ls-remote`, so no case touches the network: a repository it does not name is
one whose listing could not be fetched. One case per shape a diff can hold — a correct pin, a mismatch,
a tag the repository lacks, a pin with no tag in its comment, a trailing period, a second version or a
python version after the tag, a moving tag, a subpath action, a reusable workflow, a quoted key or
value, a flow step, two keys on one line, a folded value including a ref line edited on its own, an
anchored value, a value on a later line, a block scalar whose comment sits on its indicator line and
one whose comment sits after it, a `uses:` inside a block scalar or a `run:` string, a commented-out
step, a Markdown example, a ref that is not a commit, a Docker tag and digest, a local action, a name
that is not a repository, an unreachable repository, a file that does not parse and a file missing from
the workspace.
