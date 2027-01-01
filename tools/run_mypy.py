"""Run mypy on this tree, without the code of the main worktree.

mypy merges all folders that hold a package, so through the editable install it would still find
modules that exist only in the main worktree. This hides that folder from it."""

import sys
from pathlib import Path

from mypy.__main__ import console_entry

ROOT = Path(__file__).resolve().parents[1]
OWN = ROOT / "src"

if __name__ == "__main__":
    others = [entry for entry in sys.path if Path(entry).resolve() not in {OWN, ROOT / "tools"}]
    sys.path = [str(OWN), *(entry for entry in others if not (Path(entry) / "pairs").is_dir())]
    console_entry()
