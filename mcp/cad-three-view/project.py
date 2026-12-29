"""Run the same A3 base sheet as cad_project_step, without an MCP client."""
import argparse
import json
from pathlib import Path

import server


def main():
    parser = argparse.ArgumentParser(description="从工作区内的 STEP/STP 生成第一角 A3 三视底图")
    parser.add_argument("source", help="相对工作区的 STEP/STP 路径")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--front", type=float, nargs=3, default=(0, -1, 0))
    parser.add_argument("--right", type=float, nargs=3, default=(1, 0, 0))
    args = parser.parse_args()
    server.WORKSPACE = args.workspace.resolve(strict=True)
    try:
        result = server.cad_project_step(args.source, tuple(args.front), tuple(args.right))
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
