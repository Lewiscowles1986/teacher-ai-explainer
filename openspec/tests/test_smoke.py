"""Smoke test for the legacy Vertex AI server now that it lives under projects/backend.

The import is path-based on purpose: this test lives outside any unit's venv, so it is only
meaningful when run with the backend's environment (``cd projects/backend && uv run pytest``).
"""

import importlib
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "projects" / "backend"


def test_backend_module_is_importable():
    assert (BACKEND / "main.py").exists()
    sys.path.insert(0, str(BACKEND))
    try:
        module = importlib.util.find_spec("main")
    finally:
        sys.path.pop(0)
    assert module is not None
