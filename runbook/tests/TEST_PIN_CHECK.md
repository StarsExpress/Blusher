# TEST_PIN_CHECK — the pin check the review workflow runs

Add tests here when: you change `tools/pin_check.py` or the `facts.txt` lines it prints.

`TAGS` stands in for `git ls-remote`, so no case touches the network: a repository it does not name is
one whose listing could not be fetched. One case per shape a diff can hold — a correct pin, a mismatch,
a tag the repository lacks, a pin with no tag in its comment, a moving tag, a subpath action, a
reusable workflow, a quoted key or value, a flow-style step, a `uses:` inside a block scalar, a
Markdown example, a ref that is not a commit, a local action, a name that is not a repository and a
file missing from the workspace.
