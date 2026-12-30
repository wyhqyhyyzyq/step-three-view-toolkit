"""Build the two offline distributions from the current Git worktree, without publishing."""
import argparse
import hashlib
import io
import posixpath
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BLOB = "https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/v3.0.2/"
INCLUDE = {
    "AGENTS.md", "README.md", "三视图.ps1", "capabilities.yaml", "requirements-vision.txt",
    "docs/使用指南.md", "docs/技能与来源.md", "docs/更新记录.md",
    # Source hashes and current measurements are inputs to scripts/public_examples.py.
    "docs/verification.json", "docs/v3.0.2/verification.json",
}
EDITIONS = {
    "quote": ("报价三视图", "mechanical-quote-essentials"),
    "professional": ("专业三视图", "gbt-precision-drawing"),
}
SLDPRT_DOC = "专业三视图/SLDPRT.md"
SLDPRT_ROOT = "extras/sldprt/"
SLDPRT_REQUIRED = {
    SLDPRT_ROOT + name for name in (
        "sldprt_import.py", "sldprt_source.py", "sldprt_geometry.py", "sldprt_worker.py",
        "native.js", "sldprt_vendor/SHA256SUMS", "sldprt_vendor/README.md",
        "sldprt_vendor/solidworks-converters/LICENSE", "sldprt_vendor/solidworks-converters/NOTICE",
        "sldprt_vendor/sldprt2step/LICENSE", "sldprt_vendor/sldprt2step/NOTICE",
    )
}


def checksums(files):
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name, data in sorted(files.items())).encode()


def document_links(name, data, files, tracked):
    # Images live in the tagged repository. Keep a clickable text link even offline.
    text = re.sub(r"\[!\[([^\]\n]*)\]\([^)]+\)\]\(", r"[\1](", data.decode())
    parent = posixpath.dirname(name)

    def replace(match):
        label, url = match.groups()
        link = urlsplit(url)
        if link.scheme or link.netloc or not link.path:
            return match[0]
        target = posixpath.normpath(posixpath.join(parent, unquote(link.path)))
        if target in files:
            return match[0]
        if target not in tracked:
            raise ValueError(f"{name} 的链接无对应文件 {url}")
        suffix = url[len(link.path):]
        return f"[{label}]({BLOB}{quote(target)}{suffix})"

    return re.sub(r"!?\[([^\]\n]*)\]\(([^)\n]+)\)", replace, text).encode()


def package_files(edition, tracked):
    title, skill = EDITIONS[edition]
    other = next(s for _, s in EDITIONS.values() if s != skill)
    tracked = set(tracked)
    required = INCLUDE | {f"{title}/README.md", f".agents/skills/{skill}/SKILL.md",
                          "mcp/cad-three-view/project.py", "mcp/cad-three-view/requirements-cli.txt"}
    if edition == "professional":
        required.update(SLDPRT_REQUIRED, {SLDPRT_DOC})
    if required - tracked:
        raise ValueError(f"缺少应纳入 Git 的文件 {sorted(required - tracked)}")
    files = {}
    for name in sorted(tracked):
        if name == SLDPRT_DOC or name.startswith(SLDPRT_ROOT):
            if edition != "professional":
                continue
        elif name not in INCLUDE and not name.startswith((".agents/skills/", "mcp/cad-three-view/",
                                                          "extras/", "licenses/", "scripts/")):
            continue
        if name.startswith(f".agents/skills/{other}/") or name == "scripts/build_packages.py":
            continue
        if name.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".zip", ".pdf")):
            continue
        path = ROOT / title / name if name == "README.md" else ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"打包路径无效 {path}")
        data = path.read_bytes()
        if name == "README.md":
            data = data.replace(b"](../", b"](")
        elif name == "AGENTS.md":
            intro = f"本包默认使用{title}。先读[本版说明](README.md)和[专项技能](.agents/skills/{skill}/SKILL.md)。"
            data, count = re.subn(r"<!-- edition -->.*?<!-- /edition -->", intro, data.decode(), flags=re.DOTALL)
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
    for name, data in files.items():
        if name.endswith(".md"):
            files[name] = document_links(name, data, files, tracked)
    if edition == "professional":
        vendor = SLDPRT_ROOT + "sldprt_vendor/"
        bundled = {name.removeprefix(vendor): data for name, data in files.items()
                   if name.startswith(vendor) and "/" in name.removeprefix(vendor)}
        if checksums(bundled) != files[vendor + "SHA256SUMS"]:
            raise ValueError("专业版 SLDPRT 转换库与固定清单不一致。")
    files["SHA256SUMS.txt"] = checksums(files)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compact", action="store_true", help="用构建环境的 zopflipy 生成更小的标准 Deflate 包")
    parser.add_argument("--xz", action="store_true", help="另生成同内容的 tar.xz，使用标准库整包压缩")
    args = parser.parse_args()
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    DIST.mkdir(exist_ok=True)
    # Validate both editions before replacing the named outputs in dist/.
    with TemporaryDirectory(dir=DIST) as folder:
        stage = Path(folder)
        build(stage, set(filter(None, paths)), compact=args.compact, xz=args.xz)
        for path in sorted(stage.iterdir()):
            path.replace(DIST / path.name)


def solid_archive(stage, folder, files):
    archive = stage / (folder + ".tar.xz")
    with tarfile.open(archive, "x:xz") as tar:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(f"{folder}/{name}")
            info.size = len(data)
            info.mtime = 315532800  # Match ZIP's fixed 1980-01-01 date.
            tar.addfile(info, io.BytesIO(data))
    with tarfile.open(archive, "r:xz") as tar:
        if tar.getnames() != [f"{folder}/{name}" for name in sorted(files)] or any(
            tar.extractfile(f"{folder}/{name}").read() != data for name, data in sorted(files.items())
        ):
            raise ValueError(f"回读不一致 {archive}")
    return archive


def build(stage, tracked, *, compact=False, xz=False):
    writer = zipfile.ZipFile
    if compact:
        # Only the build environment needs Zopfli. Unpack with ordinary ZIP tools.
        from zopfli import ZipFile as writer
    archives = {}
    for edition in EDITIONS:
        files = package_files(edition, tracked)
        folder = f"step-three-view-{edition}"
        archive = stage / (folder + ".zip")
        with writer(archive, "x", compresslevel=9) as z:
            for name, data in sorted(files.items()):
                # Fixed timestamps keep builds reproducible. Windows Explorer supports Deflate.
                entry = zipfile.ZipInfo(f"{folder}/{name}")
                entry.create_system = 0
                entry.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(entry, data, compresslevel=9)
        with zipfile.ZipFile(archive) as z:
            if len(z.infolist()) != len(files) or any(z.read(f"{folder}/{k}") != v for k, v in files.items()):
                raise ValueError(f"回读不一致 {archive}")
        paths = [archive]
        if xz:
            paths.append(solid_archive(stage, folder, files))
        for path in paths:
            archives[path.name] = path.read_bytes()
            print(path.name, len(files), len(archives[path.name]))
    with (stage / "step-three-view-SHA256SUMS.txt").open("xb") as output:
        output.write(checksums(archives))


if __name__ == "__main__":
    main()
