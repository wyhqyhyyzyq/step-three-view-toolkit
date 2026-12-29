"""Offline check of the launcher's Python requirements, including version ranges."""

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def satisfied(path, legacy=None):
    try:
        from packaging.requirements import InvalidRequirement, Requirement
    except ImportError:
        return False  # A new venv still needs to install packaging.
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        text = raw.partition("#")[0].strip()
        if not text:
            continue
        try:
            req = Requirement(text)
            if req.marker is not None and not req.marker.evaluate():
                continue
            actual = legacy if legacy and req.name == "cadquery-ocp-novtk" else version(req.name)
            if actual not in req.specifier:
                return False
        except (InvalidRequirement, PackageNotFoundError):
            return False
    return True


def installed(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return None


if __name__ == "__main__":
    req_file = Path(sys.argv[1])
    legacy = installed("cadquery-ocp")
    if req_file.name == "requirements-cli.txt" and legacy:
        if installed("cadquery-ocp-novtk") or not satisfied(req_file, legacy):
            sys.exit(2)
    else:
        sys.exit(0 if satisfied(req_file) else 1)
