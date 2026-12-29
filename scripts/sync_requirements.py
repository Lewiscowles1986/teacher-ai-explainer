"""Regenerate requirements.txt from the explicit top-level dependencies in pyproject.toml.

requirements.txt mirrors only what is declared in [project].dependencies — it is not a
full export of the lock file (uv.lock is the resolved lock). This keeps the two files
from drifting without pulling in transitive dependencies.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    dependencies = project.get("dependencies", [])
    lines = [dep.strip() for dep in dependencies if dep.strip()]
    (ROOT / "requirements.txt").write_text("\n".join(lines) + "\n")
    print(f"requirements.txt: {len(lines)} top-level dependencies")


if __name__ == "__main__":
    main()
