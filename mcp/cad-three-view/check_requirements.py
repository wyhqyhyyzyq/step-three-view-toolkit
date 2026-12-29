"""Offline check of the launcher's Python requirements, including version ranges."""

import re
import sys
from importlib.metadata import PackageNotFoundError, distributions, version
from pathlib import Path


def requirements(path, parents=(), worker=False):
    path = path.resolve(strict=True)
    if path in parents:
        raise ValueError(f"循环引用依赖文件 {path}")
    worker = worker or path.name == "requirements-cli.txt"
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        text = raw.partition("#")[0].strip()
        if not text:
            continue
        include = re.fullmatch(r"(?:-r\s*|--requirement(?:\s+|=))(.+)", text)
        if include:
            child = path.parent / include[1].strip().strip("\"'")
            yield from requirements(child, (*parents, path), worker)
        else:
            yield text, worker


def satisfied(path, legacy=None, libraries=()):
    try:
        from packaging.requirements import Requirement
        from packaging.utils import canonicalize_name
    except ImportError:
        return False  # A new venv still needs to install packaging.
    try:
        # --python-libs is prepended only in geometry workers, never in the MCP server.
        overrides = {}
        for dist in distributions(path=libraries):
            overrides.setdefault(canonicalize_name(dist.name), dist.version)
        if "cadquery-ocp" in overrides:
            return False
        for text, worker in requirements(path):
            req = Requirement(text)
            if req.marker is not None and not req.marker.evaluate():
                continue
            name = canonicalize_name(req.name)
            actual = overrides.get(name) if worker else None
            if legacy and name == "cadquery-ocp-novtk":
                actual = legacy
            if (actual or version(req.name)) not in req.specifier:
                return False
    except (OSError, ValueError, RuntimeError, PackageNotFoundError):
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
    if legacy:
        # Only the existing standalone CLI may keep a matching VTK wheel.
        if (req_file.name != "requirements-cli.txt" or installed("cadquery-ocp-novtk")
                or not satisfied(req_file, legacy)):
            sys.exit(2)
    else:
        sys.exit(0 if satisfied(req_file, libraries=sys.argv[2:]) else 1)
