# V2 解析基准模块 — 任务清单

> 对应设计：detailed-design.md §5 V2（reference/analytic.py）
> 依赖：无（仅 numpy）
> 前置：无（与 V1/V3 并行）

## 任务清单

- [x] V2.1 reference 包骨架
  - `app/verification/reference/__init__.py`
  - 统一异常 `ReferenceUnavailable`（携带可读中文原因）
  - 验收：异常可构造、信息可读
  - ✅ 完成：__init__.py + ReferenceUnavailable（2026-08-07）

- [x] V2.2 单界面 Fresnel 公式
  - `fresnel_interface(n0, n1, polarization, angle_deg) -> (r, t)`：含斜入射 s/p 版本
  - **独立实现，不调用 tmm.py**（避免同源错误）
  - 验收：垂直入射空气→玻璃 r=0.2（R=0.04）；θ=0 时 s/p 一致
  - ✅ 完成：独立实现 + 裸界面/斜入射测试通过（2026-08-07）

- [x] V2.3 单层膜解析公式
  - `fresnel_single_layer(n0, n1, n2, d, wavelength, polarization, angle) -> (R, T, A)`
  - 验收：λ/4 膜 R 与裸界面一致；无吸收层时 A≡0
  - ✅ 完成：λ/4/透明/吸收/斜入射 s≠p 测试通过（2026-08-07）

- [x] V2.4 多层无吸收膜解析公式
  - `fresnel_multilayer(n_list, d_list, n0, n_out, wavelength) -> (R, T, A)`：Characteristic matrix 独立实现
  - 验收：多层法与单层公式逐点结果一致（±1e-9）
  - ✅ 完成：特征矩阵法 + 与单层公式一致性测试通过（2026-08-07）

- [x] V2.5 解析光谱计算
  - `analytic_spectrum(case, grid) -> SpectrumResult | None`：对轨 A 可解算例逐点计算
  - 数据库算例（C4/C5）与强吸收厚层（C7）返回 None
  - 验收：C1/C2/C6 在网格上输出完整光谱；C4/C5/C7 返回 None
  - ✅ 完成：C1/C2/C6 光谱 + C4/C5/C7 None 测试通过（2026-08-07）

## 变更记录

| 日期 | 变更 |
|------|------|
| 2026-08-07 | 初始建立任务清单 |
| 2026-08-07 | V2 全部完成：23 passed（含 V1）/ mypy 0 / ruff 0 |
