# V1 算例库模块 — 任务清单

> 对应设计：detailed-design.md §5 V1（cases/）
> 依赖：无（仅 numpy 与 common.py）
> 前置：无（可最先开始，与 V2/V3 并行）

## 任务清单

- [x] V1.1 cases 包骨架与数据模型
  - `app/verification/cases/__init__.py`
  - `app/verification/cases/model.py`：`CaseLayer` / `CaseConfig` / `BenchmarkCase`（frozen dataclass，字段与 common.py 契约一致）
  - 验收：模型可构造、不可变；`pytest test_verification/test_cases.py` 通过
  - ✅ 完成：model.py 转发 common.py 契约；test_common.py + test_cases.py 通过（2026-08-07）

- [x] V1.2 内置算例 C1~C3（轨 A 基础算例）
  - `app/verification/cases/builtin.py`：
    - C1 裸界面（空气→玻璃 n=1.5，无膜层）
    - C2 单层 150nm 膜（n=1.5, k=0）λ/4 干涉
    - C3 单层 200nm 膜（n=2.0, k=0.1）吸收
  - 验收：结构与详细设计 §5 V1 表一致；tracks 含 "analytic"
  - ✅ 完成：C1~C3 定义 + tracks 测试通过（2026-08-07）

- [x] V1.3 内置算例 C4~C6（数据库材料算例）
  - C4 PE 100μm 单层棚膜
  - C5 PE 80μm + EVA 60μm 双层共挤
  - C6 4 层高低折射率交替（λ/4 设计，中心 600nm）
  - 材料以**名称**引用，光学数据由 loader 从数据库加载
  - 验收：`case_id` 唯一；材料名与种子数据（PE/EVA 等）一致
  - ✅ 完成：C4~C6 定义 + 材料名一致测试通过（2026-08-07）

- [x] V1.4 内置算例 C7（降级链算例）
  - C7 单层厚吸收层（n=1.5+5.0i, d=1mm），`expect_degrade=True`
  - 验收：`expect_degrade` 标记正确
  - ✅ 完成：C7 定义 + expect_degrade 测试通过（2026-08-07）

- [x] V1.5 loader：内置算例加载
  - `app/verification/cases/loader.py`：`load_builtin_cases(db)`，校验 C4~C6 数据库材料存在且光学数据 ≥2 点
  - 数据库缺少材料时该算例标记跳过（不抛错、不中断）
  - 验收：正常加载全部算例；缺材料时跳过并给出原因
  - ✅ 完成：空库跳过 C4/C5 + 种子库全加载测试通过（2026-08-07）

- [x] V1.6 loader：数据库组合算例
  - `build_db_cases(db, max_combinations=8)`：膜材两两组合优先 + 单材料，覆盖不同厚度与层数
  - 空数据库返回空列表不抛错
  - 验收：组合数 ≤ max_combinations；组合清单可在报告中列出
  - ✅ 完成：空库/种子库组合测试通过（2026-08-07）

## 变更记录

| 日期 | 变更 |
|------|------|
| 2026-08-07 | 初始建立任务清单 |
| 2026-08-07 | V1 全部完成：11 passed / mypy 0 / ruff 0 |
