"""Build the two offline distributions from the current Git worktree, without publishing."""
import hashlib
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
EDITIONS = {
    "quote": ("报价三视图", "mechanical-quote-essentials"),
    "professional": ("专业三视图", "gbt-precision-drawing"),
}


def checksums(files):
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name, data in sorted(files.items())).encode()


def package_files(edition, tracked):
    title, skill = EDITIONS[edition]
    other = next(s for _, s in EDITIONS.values() if s != skill)
    files = {}
    for name in tracked:
        if name.startswith(("downloads/", "报价三视图/", "专业三视图/", f".agents/skills/{other}/")):
            continue
        if name in {"scripts/build_packages.py", "docs/v2.1.1/发布核对.md"}:
            continue
        path = ROOT / name
        if name == "README.md":
            path = ROOT / title / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"打包路径无效 {path}")
        data = path.read_bytes()
        if name == "README.md":
            data = data.replace(b"](../", b"](")
        elif name == "AGENTS.md":
            intro = f"本包默认使用{title}。先读[本版说明](README.md)和[专项技能](.agents/skills/{skill}/SKILL.md)。"
            data, count = re.subn(r"<!-- edition -->.*?<!-- /edition -->", intro, data.decode(), flags=re.S)
            if count != 1:
                raise ValueError("AGENTS.md 的版本段落缺失或重复")
            data = data.encode()
        elif name == "docs/技能与来源.md":
            data = b"".join(line for line in data.splitlines(keepends=True) if other.encode() not in line)
        elif name in {".agents/skills/cad-three-view-workflow/SKILL.md", f".agents/skills/{skill}/SKILL.md"}:
            data = data.decode().replace("需要完整版/报价范围时分别读 `gbt-precision-drawing` 或 `mechanical-quote-essentials`",
                                         f"本包专项流程读 `{skill}`")
            data = data.replace("按 `mechanical-quote-essentials` 的", f"按 `{skill}` 的")
            data = data.replace("只要报价关键参数时使用 mechanical-quote-essentials。", "")
            data = data.replace("完整工程图任务使用gbt-precision-drawing。", "").encode()
        files[name] = data
    files["SHA256SUMS.txt"] = checksums(files)
    return files


def main():
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    DIST.mkdir(exist_ok=True)
    archives = {}
    for edition in EDITIONS:
        files = package_files(edition, sorted(filter(None, paths)))
        folder = f"step-three-view-{edition}"
        archive = DIST / (folder + ".zip")
        with zipfile.ZipFile(archive, "x") as z:
            for name, data in sorted(files.items()):
                # Fixed timestamps keep builds reproducible. Windows Explorer supports Deflate.
                z.writestr(zipfile.ZipInfo(f"{folder}/{name}"), data, zipfile.ZIP_DEFLATED, 9)
        with zipfile.ZipFile(archive) as z:
            if len(z.infolist()) != len(files) or any(z.read(f"{folder}/{k}") != v for k, v in files.items()):
                raise ValueError(f"回读不一致 {archive}")
        archives[archive.name] = archive.read_bytes()
        print(archive.name, len(files), len(archives[archive.name]))
    with (DIST / "step-three-view-SHA256SUMS.txt").open("xb") as output:
        output.write(checksums(archives))


if __name__ == "__main__":
    main()
