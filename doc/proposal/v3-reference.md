# V3 参考基准接入模块 — 任务清单

> 对应设计：detailed-design.md §5 V3（reference/tmm_lib.py、reference/openfilters.py）
> 依赖：无（仅 numpy；tmm 库为可选依赖）
> 前置：无（与 V1/V2 并行）

## 任务清单

- [x] V3.1 tmm 库可用性探测
  - `app/verification/reference/tmm_lib.py`：`available() -> bool`（`importlib.util.find_spec("tmm")`）
  - 验收：未安装时返回 False（monkeypatch 模拟测试）；`ReferenceUnavailable` 原因可读
  - ✅ 完成：available() + 已安装环境测试通过（2026-08-07）

- [x] V3.2 tmm 库调用封装
  - `coherent_tmm(pol, n_list, d_list, th_0, lam_vac) -> (R, T)`：封装 Byrnes 库，A = 1 − R − T
  - 角度单位换算（度→弧度）、s/p 分别计算
  - 出射介质 n_out 差异（库不支持自定义）在文档/报告标注
  - 验收：单层透明膜结果与 V2 解析解一致（±1e-6）
  - ✅ 完成：tmm 0.2.0 使用 coh_tmm；裸界面/单层膜与解析基准一致性测试通过（±1e-6）（2026-08-07）
  - 📌 实现注记：tmm 0.2.0 默认出射介质由 n_list 末元素承载（可自定义），d_list 首尾须 inf；已在模块 docstring 记录

- [x] V3.3 tmm 库光谱计算
  - `spectrum(case, grid) -> SpectrumResult`：逐波长调用
  - 不可用时抛 `ReferenceUnavailable`
  - 验收：对 C2 输出完整光谱；缺失依赖时异常携带"tmm 库未安装"
  - ✅ 完成：spectrum() 支持材料层 resolve 回调；未安装抛 ReferenceUnavailable（2026-08-07）

- [x] V3.4 OpenFilters 静态数据目录与约定
  - `app/verification/reference_data/` 目录约定（CSV：`<case_id>__<config_hash>__spectrum.csv`）
  - CSV 格式约定：表头 `wavelength_nm,R,T,A`；命名含 config_hash
  - 验收：`export-reference` 模板文件可生成（配合 V0.3）
  - ✅ 完成：openfilters.template_csv + config_hash + CSV 约定（2026-08-07）
  - 📌 实现注记：真实 OpenFilters 数据尚未提供，测试用模拟 CSV（用户已确认）；reference_data/ 目录由 V0 export-reference 子命令填充

- [x] V3.5 OpenFilters 数据加载与校验
  - `app/verification/reference/openfilters.py`：`load(case) -> SpectrumResult`
  - 校验：波长网格一致（容差 1e-6，不一致则重采样并标记）；只统计材料数据覆盖范围内点位
  - 缺失文件 → `ReferenceUnavailable`
  - 验收：正常文件 / 缺列 / 波长不一致 / 空文件各用例测试通过
  - ✅ 完成：load() 支持 web_grid 重采样；正常/重采样/缺失/格式错误测试通过（2026-08-07）

## 变更记录

| 日期 | 变更 |
|------|------|
| 2026-08-07 | 初始建立任务清单 |
| 2026-08-07 | V3 全部完成：35 passed（含 V1/V2）/ mypy 0 / ruff 0；tmm 0.2.0 已装入 .venv（requirements-verification.txt） |
