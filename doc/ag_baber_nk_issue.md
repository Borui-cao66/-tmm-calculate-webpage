# Ag（Babar）nk 数据与曲线一致性核查报告

> 生成时间：2026-08-12
>
> 触发场景：使用从数据库导入的 `ag_baber` 材料 nk 数据生成的 nk 曲线，与
> [refractiveindex.info](https://refractiveindex.info) 标准数据存在不一致。

## 1. 结论摘要

| 环节 | 结论 |
|------|------|
| 数据点（RII yml → 导出 CSV） | 逐点一致，无格式转换错误、无数据丢失 |
| CSV → 数据库导入 | 修复前无法导入带 `#` 注释头的导出文件；**已修复**，现逐点无损 |
| nk 曲线插值 | n 采用 log-log 插值，与 RII 官网线性连线在紫外区（~320 nm）最大差 |Δn|=0.062，k 完全一致 |
| 历史图片（`doc/rii_compare_images/ag_baber_*.png`） | 为已删除临时脚本的产物，曲线形状与标准数据不符（疑似波长范围截断），已不再引用 |

**核心结论**：数据本身（69 个数据点）与 refractiveindex.info 的 Ag Babar 标准数据完全一致；
不一致主要来自 **① CSV 导入接口无法解析项目自产导出格式** 与 **② n 曲线的插值方式与官网显示约定不同** 两个环节。

## 2. 数据验证

### 2.1 源数据链路（yml → CSV）

- 源文件：`_downloads/rii-db/database/data/main/Ag/nk/Babar.yml`
  （S. Babar and J. H. Weaver, Appl. Opt. 54, 477-481 (2015)，`tabulated nk`，69 点）
- 导出脚本：`_downloads/rii_export.py`（波长 µm → nm ×1000，仅保留 n>0 且 k 有效区间）
- 导出文件：`data/RefractiveIndex.info/nk数据库/金属/Ag_Babar.csv`（`wavelength_nm,n,k`）
- 验证结果：CSV 与 yml 逐点一致；69 点，波长 206.6 ~ 12400 nm，
  n ∈ [0.048, 5.079]，k ∈ [0.466, 86.53]。

### 2.2 导入链路（CSV → 数据库）

- 入口：`material_service.py::parse_csv_points` / `import_csv`（网页"材料库 → CSV 导入"）
- 问题：导出 CSV 带有 `#` 注释头（material/category/reference/columns 等），
  `csv.reader` 将首行 `# material` 当作表头，导致 `wavelength_nm,n,k` 无法识别而报
  "CSV 表头无法识别"。
- 修复：`parse_csv_points` 在表头识别前剔除 `#` 注释行（`material_service.py`），
  导入界面提示同步说明支持 `#` 注释行（`tab_materials.js`）。
- 验证：完整粘贴 `Ag_Babar.csv`（含注释头）导入临时库，69 点全部成功，
  max|Δwl| = max|Δn| = max|Δk| = 0（逐点无损）。

## 3. 图像生成流程检查

项目后端当前没有 nk 曲线渲染模块（`chart_service.py` 仅有 R/T/A 光谱、对比、雷达、结构示意图）；
`doc/rii_compare.md` 中 Ag_Babar 的 n/k 图（`doc_rii_compare.py` 生成）直接连线数据点，数据正确。

历史遗留图片 `doc/rii_compare_images/ag_baber_nk.png` / `ag_baber_tr.png`
（2026-08-11 深夜生成，生成脚本已删除）中曲线的形状特征（n 无 0.4 µm 深谷、k 无 0.35 µm 峰、
k 完全单调）与标准 Ag 全波段数据不符，疑似仅绘制长波段或数据处理错误，不作为有效参考。

## 4. 根因分析与修正措施

### 4.1 根因

1. **导入接口与导出格式自洽性缺陷**（已修复）：项目导出的 CSV 带 `#` 注释头，
   导入接口未做注释行剔除，导致粘贴导出文件直接失败或需要手工裁剪。
2. **插值约定差异**（已量化，非缺陷）：`interpolate_nk` 对 n 采用**对数-对数插值**
   （宽波段幂律近似，全项目光学计算统一约定）；RII 官网对 tabulated 数据采用数据点
   线性连线。二者在 n 急剧变化的紫外区（约 320 nm）最大差异 0.062（相对约 12%），
   400 nm 以上差异 < 0.002。k 均为线性插值，完全一致。
3. **历史临时脚本产物**（已弃用）：`ag_baber_nk.png` / `ag_baber_tr.png` 由已删除脚本生成，
   与标准数据不符，勿作为比对基准。

### 4.2 修正措施

- `backend/app/services/material_service.py`：`parse_csv_points` 剔除 `#` 注释行，
  使 RII 导出 CSV 可直接粘贴导入。
- `backend/app/static/js/tab_materials.js`：导入界面提示说明支持 `#` 注释行。
- 新增质量控制工具 `_downloads/verify_nk_data.py`（见下），用于导入无损验证与曲线一致性量化。
- 生成修正版 nk 曲线对比图 `doc/Ag_Babar_nk_corrected.png`（左：官网线性连线；右：项目插值）。

## 5. 验证结果

运行 `python _downloads/verify_nk_data.py`：

```
数据点: 69, 波长 206.60 ~ 12400.00 nm, n ∈ [0.0480, 5.0790], k ∈ [0.4660, 86.5300]
导入: 69 点 (源 69 点)
逐点误差: max|Δwl|=0.000e+00, max|Δn|=0.000e+00, max|Δk|=0.000e+00
导入无损: 与源 CSV 逐点一致
插值曲线差异 (interpolate_nk vs RII 线性连线):
  max|Δn|=0.0618 @ 320.2 nm, max|Δk|=0.0000
曲线偏差在容差 0.10 内
结论: 通过
```

- **数据点偏差：0**（完全一致）
- **曲线偏差**：仅 n 在 320 nm 附近 0.062（log-log 与线性插值的显示差异），
  400 nm 以上可忽略；k 无差异。偏差在可接受范围内。

## 6. 质量控制流程（防止复发）

`_downloads/verify_nk_data.py` 为通用 nk 数据验证工具，建议在以下时机运行：

```
python _downloads/verify_nk_data.py [CSV 路径] [材料名]
```

它自动完成：
1. **导入无损校验**：用生产代码 `import_csv` 导入到临时库，与源 CSV 逐点对比
   （max|Δwl|/|Δn|/|Δk| ≤ 1e-12 才通过）；
2. **曲线一致性量化**：对比 `interpolate_nk` 插值曲线与官网线性连线，输出最大偏差位置；
3. **对比图生成**：输出到 `doc/<材料>_nk_corrected.png`，供人工核对。

退出码 0 = 通过，1 = 存在异常，可接入 CI 或发布前检查。

## 7. 说明

- 项目对 n 使用 log-log 插值是**有意设计**（宽波段折射率近似幂律，保证光学计算管线一致），
  本次核查确认其与官网数据点一致、曲线偏差已量化，不建议为迎合显示而改变计算插值；
  如需与官网外观严格一致的可视化，应直接连线数据点（如 `doc_rii_compare.py` 的做法）。
- 若网页中仍出现导入失败，请确认粘贴内容的第一行包含 `wavelength_nm,n,k` 表头
  （`#` 注释行现在会被自动忽略）。
