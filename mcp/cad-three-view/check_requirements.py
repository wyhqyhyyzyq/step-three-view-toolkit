"""Offline check of the launcher's Python requirements, including version ranges."""

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def satisfied(path):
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
            if version(req.name) not in req.specifier:
                return False
        except (InvalidRequirement, PackageNotFoundError):
            return False
    return True


if __name__ == "__main__":
    sys.exit(0 if satisfied(Path(sys.argv[1])) else 1)
