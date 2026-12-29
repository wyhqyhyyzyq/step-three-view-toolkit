"""Configure and verify this stdio server for a Windows Codex project."""
import argparse
import asyncio
from datetime import timedelta
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import tomllib


NAME = "cad-three-view"
HERE = Path(__file__).resolve().parent
TOOLS = {"cad_project_step", "cad_projection_edges", "cad_dimension_projection", "cad_render_sheet"}


async def connect(settings):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    launch = StdioServerParameters(command=settings["command"], args=settings["args"],
                                   env={"PYTHONIOENCODING":"utf-8"})
    async with stdio_client(launch) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=90)) as session:
            init = await session.initialize()
            names = sorted(t.name for t in (await session.list_tools()).tools)
            if set(names) != TOOLS or init.serverInfo.name != NAME:
                raise RuntimeError("MCP 标识或工具清单与本包不符。")
            return {"server":init.serverInfo.name, "transport":"stdio",
                    "protocol":init.protocolVersion, "tools":names}


def can_import(exe, libraries):
    check = "import sys; sys.path[:0]=sys.argv[1:]; import OCP, ezdxf, pymupdf"
    for code, paths in [("from mcp.server.fastmcp import FastMCP", []), (check, libraries)]:
        process = subprocess.run([str(exe), "-B", "-c", code, *map(str, paths)], capture_output=True)
        if process.returncode:
            return False
    return True


def verify(settings):
    # Probe with the same interpreter and arguments that Codex will use.
    process = subprocess.run([settings["command"], "-B", str(Path(__file__).resolve()), "--probe"],
                             input=json.dumps(settings), text=True, encoding="utf-8",
                             env=dict(os.environ, PYTHONIOENCODING="utf-8"), check=True,
                             stdout=subprocess.PIPE, timeout=120)
    return json.loads(process.stdout)


def setup(root, libraries):
    if sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8:
        raise ValueError("请使用 64 位 Python 3.12 运行连接程序。")
    if not root.is_dir():
        raise ValueError("未找到所选工程目录。")
    config = root/".codex"/"config.toml"
    raw = config.read_text(encoding="utf-8-sig") if config.is_file() else ""
    current = tomllib.loads(raw).get("mcp_servers", {}).get(NAME)
    server_args = ["-B", str(HERE/"server.py"), "--workspace", str(root)]
    if current and current.get("args", [])[:4] == server_args and not libraries:
        info = verify(current)
        print(json.dumps(info, ensure_ascii=False))
        print(f"连接配置已通过复查：{config}")
        return
    executable = Path(sys.executable)
    if not can_import(executable, libraries):
        if libraries:
            raise ValueError("给定的本地库目录或当前解释器未提供运行依赖。")
        env_dir = root/".venv-cad-three-view"
        executable = env_dir/"Scripts"/"python.exe"
        if not executable.exists():
            print("正在解压目录中创建 Python 环境。", flush=True)
            subprocess.run([sys.executable,"-m","venv",str(env_dir)],check=True)
        if not can_import(executable, []):
            print("正在安装几何内核和 MCP 依赖。初次安装需要联网。", flush=True)
            subprocess.run([str(executable),"-m","pip","install","-r",str(HERE/"requirements.txt")],check=True)
    for lib in libraries:
        server_args.extend(["--python-libs",str(lib)])
    settings = {"command":str(executable), "args":server_args, "startup_timeout_sec":90,
                "tool_timeout_sec":650, "enabled":True}
    if current is not None and current != settings:
        raise ValueError(f"工程已有同名且内容不同的 MCP 配置。现有配置保留在 {config}。")
    info = verify(settings)
    if current is None:
        section = [f"[mcp_servers.{NAME}]"]
        for key, val in settings.items():
            section.append(f"{key} = {json.dumps(val, ensure_ascii=False)}")
        updated = raw.rstrip() + ("\n\n" if raw.strip() else "") + "\n".join(section) + "\n"
        if tomllib.loads(updated)["mcp_servers"][NAME] != settings:
            raise ValueError("生成的项目配置回读失败。")
        config.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=config.parent, delete=False, suffix=".tmp") as f:
            draft = Path(f.name)
            f.write(updated.encode("utf-8"))
        try:
            prior = config.read_text(encoding="utf-8-sig") if config.is_file() else ""
            if prior != raw:
                raise RuntimeError("写入期间配置已由其他程序更改，请重新运行。")
            draft.replace(config)
        finally:
            draft.unlink(missing_ok=True)
    print(json.dumps(info, ensure_ascii=False))
    print(f"已验证四个工具并配置此工程：{config}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="为这个工程配置三视图 MCP")
    parser.add_argument("--workspace",type=Path, default=HERE.parent.parent)
    parser.add_argument("--python-libs",type=Path,action="append",default=[])
    parser.add_argument("--probe",action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.probe:
        print(json.dumps(asyncio.run(connect(json.load(sys.stdin))), ensure_ascii=False))
    else:
        setup(options.workspace.resolve(),[p.resolve(strict=True) for p in options.python_libs])
