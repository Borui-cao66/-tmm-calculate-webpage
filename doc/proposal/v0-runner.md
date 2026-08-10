# V0 编排器模块 — 任务清单

> 对应设计：detailed-design.md §5 V0（cli.py、runner.py）
> 依赖：V1~V5 全部模块
> 前置：V1~V5 完成

## 任务清单

- [x] V0.1 验证包骨架
  - `app/verification/__init__.py`、`app/verification/common.py`：模块间唯一数据契约
  - 数据结构：`CaseLayer` / `CaseConfig` / `BenchmarkCase` / `SpectrumResult` / `ComparisonInput` / `PointDeviation` / `ComparisonSummary`（frozen dataclass）
  - 验收：`pytest test_verification/test_common.py` 通过（数据对象可构造、不可变）

- [x] V0.2 runner 主流程
  - `app/verification/runner.py`：加载算例 → 逐例复用 `calculation_service._compute_wavelength`（与线上同一降级链）取网页结果 → 按 tracks 调 V2/V3 基准 → V4 对比 → V5 出报告（HTML/PDF）
  - 数据库算例 n/k 用 `interpolate_nk` 在算例网格预插值（`_make_resolver` 带缓存）
  - 基准不可用（`ReferenceUnavailable`）时记录跳过、不中断整体
  - 读取降级事件供降级链验证（C7），产出 `RunSummary`（overall_pass/evaluated/passed/failed）
  - 验收：最小算例（C2）端到端跑通，输出汇总 PASS/FAIL

- [x] V0.3 CLI 入口
  - `app/verification/cli.py`（argparse 子命令）：
    - `run`（支持 `--cases C1,C3`、`--db-only`、`--out`、`--no-pdf`、`--no-charts`）
    - `list-cases`（打印可用算例清单）
    - `export-reference`（导出 OpenFilters 输入模板）
  - 退出码：0 = 全部通过，1 = 存在 FAIL
  - 验收：三个子命令均可执行；`run` 退出码正确

- [x] V0.4 端到端冒烟测试
  - `tests/test_verification/test_runner.py`：最小算例全链路冒烟、退出码（0/1）、基准缺失跳过、降级算例记录、数据库算例、模板导出
  - 验收：`pytest test_verification/` 全绿；ruff / mypy strict 0 告警

## 变更记录

| 日期 | 变更 |
|------|------|
| 2026-08-07 | 初始建立任务清单 |
| 2026-08-07 | V0.2 runner.py 完成（复用网页降级链、材料插值解析器、基准缺失跳过、降级记录）；V0.3 cli.py 完成（run/list-cases/export-reference + 退出码）；V0.4 test_runner.py 10 项全绿；真实 CLI 端到端验证（C2 PASS + HTML/PDF 报告落盘） |
