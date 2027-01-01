"""Check that Python and the installed packages are those of this tree's uv.lock, and that it fits pyproject.toml."""

import platform
import sys
import tomllib
from importlib.metadata import distributions
from pathlib import Path
from typing import Any

from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def locked_versions(lock: dict[str, Any]) -> dict[str, str]:
    """The packages that the lock file wants on this platform, without the project itself."""
    packages = {package["name"]: package for package in lock["package"]}
    project = next(package for package in lock["package"] if "editable" in package["source"])
    wanted: dict[str, str] = {}
    to_visit = list(project.get("dependencies", []))
    for group in project.get("dev-dependencies", {}).values():
        to_visit += group
    while to_visit:
        dependency = to_visit.pop()
        name = dependency["name"]
        if name in wanted or ("marker" in dependency and not Marker(dependency["marker"]).evaluate()):
            continue
        wanted[name] = packages[name]["version"]
        to_visit += packages[name].get("dependencies", [])
    return wanted


def _stale_parts(project: dict[str, Any], lock: dict[str, Any]) -> list[str]:
    """What pyproject.toml asks for, but uv.lock was not made for."""
    metadata = next(package for package in lock["package"] if "editable" in package["source"]).get("metadata", {})
    locked = {"dependencies": metadata.get("requires-dist", []), **metadata.get("requires-dev", {})}
    wanted = {"dependencies": project["project"].get("dependencies", []), **project.get("dependency-groups", {})}
    stale = []
    for group in sorted(locked.keys() | wanted.keys()):
        in_lock = {(entry["name"], SpecifierSet(entry.get("specifier", ""))) for entry in locked.get(group, [])}
        requirements = [Requirement(text) for text in wanted.get(group, [])]
        if in_lock != {(str(canonicalize_name(r.name)), r.specifier) for r in requirements}:
            stale.append(group)
    if SpecifierSet(lock["requires-python"]) != SpecifierSet(project["project"]["requires-python"]):
        stale.append("requires-python")
    return stale


def differences(wanted: dict[str, str], installed: dict[str, str]) -> list[str]:
    return [
        f"{name}: uv.lock has {wanted.get(name, 'nothing')}, installed is {installed.get(name, 'nothing')}"
        for name in sorted(wanted.keys() | installed.keys())
        if wanted.get(name) != installed.get(name)
    ]


def main() -> int:
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    stale = _stale_parts(tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8")), lock)
    if stale:
        print(f"uv.lock doesn't fit pyproject.toml ({', '.join(stale)}); run 'uv lock'")
        return 1
    python = platform.python_version()
    if python not in SpecifierSet(lock["requires-python"]):
        print(f"Python is {python}, but uv.lock wants {lock['requires-python']}; run 'uv sync'")
        return 1
    wanted = locked_versions(lock)
    installed = {str(canonicalize_name(d.metadata["Name"])): d.version for d in distributions()}
    installed.pop("pairs", None)
    found = differences(wanted, installed)
    if found:
        print("The installed packages don't match uv.lock; run 'uv sync' in the worktree that holds the .venv:")
        print("\n".join(f"  {line}" for line in found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
