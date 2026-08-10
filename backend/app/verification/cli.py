"""V0 CLI 入口（v0-runner.md V0.3，argparse 子命令）。

用法：
  python -m app.verification.cli run [--cases C1,C3] [--db-only] [--out DIR]
                                     [--no-pdf] [--no-charts]
  python -m app.verification.cli list-cases
  python -m app.verification.cli export-reference [--out DIR] [--case C2]

退出码：0 = 全部通过；1 = 存在 FAIL（或运行异常）。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from app.verification.common import TRACK_OPENFILTERS

if TYPE_CHECKING:
    from argparse import Namespace

    from sqlalchemy.orm import Session


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.verification.cli",
        description="计算结果正确性验证系统（V0~V5）。",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="执行完整验证并输出报告")
    run_p.add_argument(
        "--cases", type=_parse_case_ids, default=None,
        help="仅运行指定算例（逗号分隔，如 C1,C3）",
    )
    run_p.add_argument("--db-only", action="store_true", help="仅运行数据库组合算例")
    run_p.add_argument("--out", type=Path, default=None, help="报告输出目录")
    run_p.add_argument("--no-pdf", action="store_true", help="不渲染 PDF（仅 HTML）")
    run_p.add_argument("--no-charts", action="store_true", help="跳过图表生成")

    sub.add_parser("list-cases", help="打印可用算例清单")

    export_p = sub.add_parser(
        "export-reference", help="导出 OpenFilters 基准数据输入模板"
    )
    export_p.add_argument("--out", type=Path, default=None, help="输出目录")
    export_p.add_argument("--case", default=None, help="仅导出指定算例")
    return parser


def _parse_case_ids(value: str) -> tuple[str, ...]:
    """逗号分隔的算例 id 列表。"""
    return tuple(item.strip() for item in value.split(",") if item.strip())


def main(argv: list[str] | None = None) -> int:
    """CLI 入口；返回进程退出码。"""
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "run":
            return _cmd_run(args)
        if args.command == "list-cases":
            return _cmd_list_cases()
        if args.command == "export-reference":
            return _cmd_export_reference(args)
    except Exception as exc:  # 顶层兜底：异常 → 非零退出码
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    return 2


def _db_session() -> Session:
    """打开应用数据库会话（未建表时先建表）。"""
    from app.database import SessionLocal, init_db

    init_db()
    return SessionLocal()


def _cmd_run(args: Namespace) -> int:
    from app.verification.runner import run

    db = _db_session()
    try:
        summary = run(
            db,
            case_ids=args.cases,
            db_only=args.db_only,
            output_dir=args.out,
            render_pdf=not args.no_pdf,
            generate_charts=not args.no_charts,
        )
    finally:
        db.close()

    print(f"算例总数：{summary.total}｜参与对比：{summary.evaluated}｜"
          f"达标：{summary.passed}｜未达标：{summary.failed}")
    if summary.skipped:
        print("跳过算例：")
        for reason in summary.skipped:
            print(f"  - {reason}")
    if summary.notes:
        print("备注：")
        for note in summary.notes:
            print(f"  - {note}")
    for path in summary.reports:
        print(f"报告：{path}")
    print(f"总体结论：{'✅ PASS' if summary.overall_pass else '❌ FAIL'}")
    return 0 if summary.overall_pass else 1


def _cmd_list_cases() -> int:
    from app.verification.cases.builtin import builtin_cases

    for case in builtin_cases():
        tracks = "、".join(sorted(case.tracks)) or "（无基准，降级验证）"
        print(f"{case.case_id}  {case.name}｜{tracks}｜{case.description}")
    print("（数据库组合算例可用：python -m app.verification.cli run --db-only）")
    return 0


def _cmd_export_reference(args: Namespace) -> int:
    from app.verification.cases.builtin import builtin_cases
    from app.verification.reference.openfilters import config_hash, template_csv

    cases = builtin_cases()
    if args.case is not None:
        cases = [c for c in cases if c.case_id == args.case]
        if not cases:
            print(f"未找到算例 {args.case}", file=sys.stderr)
            return 2
    out_dir = args.out or Path("openfilters_templates")
    out_dir.mkdir(parents=True, exist_ok=True)
    exported = 0
    for case in cases:
        if TRACK_OPENFILTERS not in case.tracks:
            continue  # 无轨 B OpenFilters 基准的算例不导出
        filename = f"{case.case_id}__{config_hash(case.config)}__spectrum.csv"
        (out_dir / filename).write_text(
            template_csv(case), encoding="utf-8"
        )
        exported += 1
    print(f"已导出 {exported} 个 OpenFilters 输入模板至 {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
