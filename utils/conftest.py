"""Present so pytest puts utils/ (the repo root dir) on sys.path, which lets the tests
import check_layout and sync_requirements as modules rather than by file path."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
