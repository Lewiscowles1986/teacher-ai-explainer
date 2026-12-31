"""Regenerate requirements.txt for a Python unit from its explicit top-level dependencies.

requirements.txt mirrors only what is declared in [project].dependencies of a unit's
pyproject.toml — it is not a full export of the lock file (uv.lock is the resolved lock).
This keeps the two files from drifting without pulling in transitive dependencies, and gives
the security audit a stable, human-readable list to scan per unit.

Usage: python utils/sync_requirements.py [unit-dir ...]   (default: projects/backend)
"""

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_UNITS = ["projects/backend"]


def sync(unit: Path) -> int:
    project = tomllib.loads((unit / "pyproject.toml").read_text())["project"]
    dependencies = project.get("dependencies", [])
    lines = [dep.strip() for dep in dependencies if dep.strip()]
    (unit / "requirements.txt").write_text("\n".join(lines) + "\n")
    print(f"{unit.relative_to(ROOT) if unit.is_relative_to(ROOT) else unit}/requirements.txt: "
          f"{len(lines)} top-level dependencies")
    return len(lines)


def main(argv: list[str] | None = None) -> None:
    args = (argv or sys.argv[1:]) or DEFAULT_UNITS
    for name in args:
        sync((ROOT / name).resolve())


if __name__ == "__main__":
    main()
