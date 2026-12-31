"""Tests for the layout checker — the rules a maintainer or agent cannot see are the ones
that rot, so each rule gets a failing fixture here."""

import textwrap
from pathlib import Path

import check_layout


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content))


def _python_unit(root: Path, shelf: str, name: str, packages=("pkg",), dependencies=()) -> Path:
    unit = root / shelf / name
    deps = "".join(f'    "{dep}",\n' for dep in dependencies)
    _write(unit / "pyproject.toml", f"""
        [project]
        name = "{name}"
        version = "0.1.0"
        requires-python = ">=3.11"
        dependencies = [
        {deps}]

        [dependency-groups]
        dev = ["pytest>=8.0", "ruff>=0.6"]

        [build-system]
        requires = ["hatchling"]
        build-backend = "hatchling.build"

        [tool.hatch.build.targets.wheel]
        packages = [{", ".join(f'"{p}"' for p in packages)}]
    """)
    _write(unit / "uv.lock", "")
    for package in packages:
        _write(unit / package / "__init__.py", "")
    return unit


def _node_unit(root: Path, shelf: str, name: str) -> Path:
    unit = root / shelf / name
    _write(unit / "package.json", "{}")
    _write(unit / "package-lock.json", "{}")
    return unit


def _valid_repo(root: Path) -> None:
    _python_unit(root, "libs", "core")
    _python_unit(root, "projects", "backend", packages=("backend",))
    _node_unit(root, "projects", "frontend")
    _python_unit(root, "utils", "repo-utils")


def test_clean_layout_passes(tmp_path):
    _valid_repo(tmp_path)
    assert check_layout.check(tmp_path) == []


def test_manifest_at_the_root_is_reported(tmp_path):
    _valid_repo(tmp_path)
    _write(tmp_path / "pyproject.toml", "[project]\nname = 'flat'\n")
    assert any("pyproject.toml" in problem for problem in check_layout.check(tmp_path))


def test_loose_directory_under_a_shelf_is_reported(tmp_path):
    _valid_repo(tmp_path)
    (tmp_path / "libs" / "leftovers").mkdir()
    assert any("libs/leftovers" in problem for problem in check_layout.check(tmp_path))


def test_nested_manifest_is_reported(tmp_path):
    _valid_repo(tmp_path)
    _write(tmp_path / "projects" / "backend" / "inner" / "package.json", "{}")
    assert any("nested" in problem for problem in check_layout.check(tmp_path))


def test_python_unit_needs_a_lock(tmp_path):
    _valid_repo(tmp_path)
    (tmp_path / "libs" / "core" / "uv.lock").unlink()
    assert any("no committed uv.lock" in problem for problem in check_layout.check(tmp_path))


def test_node_unit_needs_a_lock(tmp_path):
    _valid_repo(tmp_path)
    (tmp_path / "projects" / "frontend" / "package-lock.json").unlink()
    problems = check_layout.check(tmp_path)
    assert any("no committed package-lock.json" in problem for problem in problems)


def test_mixed_language_unit_is_reported(tmp_path):
    _valid_repo(tmp_path)
    _write(tmp_path / "libs" / "core" / "package.json", "{}")
    assert any("one language" in problem for problem in check_layout.check(tmp_path))


def test_lib_importing_a_project_is_reported(tmp_path):
    _valid_repo(tmp_path)
    _write(tmp_path / "libs" / "core" / "pkg" / "uses_backend.py",
           "from backend import thing\n")
    problems = check_layout.check(tmp_path)
    assert any("may not import 'backend'" in problem for problem in problems)


def test_lib_import_in_a_comment_is_not_a_violation(tmp_path):
    _valid_repo(tmp_path)
    _write(tmp_path / "libs" / "core" / "pkg" / "doc.py",
           "# from backend import thing is only a note\nimport json\n")
    assert check_layout.check(tmp_path) == []


def test_lib_importing_a_stdlib_module_is_fine(tmp_path):
    _valid_repo(tmp_path)
    _write(tmp_path / "libs" / "core" / "pkg" / "ok.py",
           "import json\nfrom pathlib import Path\n")
    assert check_layout.check(tmp_path) == []


def test_main_exits_non_zero_and_explains(tmp_path, capsys):
    _valid_repo(tmp_path)
    _write(tmp_path / "requirements.txt", "")
    assert check_layout.main([str(tmp_path)]) == 1
    assert "AGENTS.md" in capsys.readouterr().out
