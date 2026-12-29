"""Run the projection or automatic workflow locally without an MCP client."""
import argparse
import json
from pathlib import Path

import server


def main():
    parser = argparse.ArgumentParser(description="从工作区内的 STEP/STP 生成第一角 A3 三视底图或自动标注稿")
    parser.add_argument("source", help="相对工作区的 STEP/STP 路径")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--auto", nargs="?", choices=["quote", "professional"], const=server.default_mode(),
                        help="自动选视向、选尺寸和排版，省略模式时采用本包默认用途")
    parser.add_argument("--front", nargs=3, type=float)
    parser.add_argument("--right", nargs=3, type=float)
    parser.add_argument("--gear", help="工作区内直齿圆柱齿轮设计数据 JSON 路径，与 --auto 合用")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("--workspace 必须指向已有目录。")
    server.WORKSPACE = args.workspace.resolve()
    try:
        if args.gear and not args.auto:
            parser.error("--gear 仅适用于 --auto。")
        if args.auto:
            gear = None
            if args.gear:
                path = server.source_file(args.gear, {".json"})
                gear = server.GearSpec.model_validate_json(path.read_text(encoding="utf-8-sig"))
            result = server.cad_auto_three_view(args.source, args.auto, args.front, args.right, gear)
        else:
            result = server.cad_project_step(args.source, args.front or (0, -1, 0), args.right or (1, 0, 0))
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
