---
description: Run Blusher's format, style and naming checks on this repository
---
Run the checks from the project root and report what they say:

```bash
python3 -m blusher check . $ARGUMENTS
```

Exit code 0 is clean, 1 is a finding, and 2 is "the checks could not run". A 2 is not a clean result:
say what was wrong (the path, or the `[tool.blusher]` table) and stop. For a 1, list each finding and
fix it; do not add anything to `exclude` without asking the owner.
