"""`python -m blusher ...` is the same as the `blusher` command."""

import sys

from blusher.cli import main

if __name__ == "__main__":
    sys.exit(main())
