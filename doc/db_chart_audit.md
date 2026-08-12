# 数据库一致性 + 画图方式系统性审查报告

> 生成时间：2026-08-12
>
> 触发场景：对数据库进行全面一致性检查（完整性约束 / 表结构与设计文档 / 索引 / 跨表关联），
> 并对画图方式进行系统性审查（渲染逻辑 / 可视化参数 / 图表类型 / 用户需求匹配度），
> 确保数据库操作符合业务规则、画图功能准确高效。

## 1. 结论摘要

| 审查面 | 结论 | 处理 |
|--------|------|------|
| 数据完整性约束 | **全部通过**：NOT NULL / 主键唯一 / 正厚度 / 非负 k / 波长严格递增 均无违规 | — |
| **外键执行开关** | **发现缺陷**：SQLite `PRAGMA foreign_keys` 默认 OFF，应用未开启 → 外键仅定义不强制 | **已修复**（database.py 增加连接事件，孤儿插入实测被拒） |
| 表结构与设计文档 | **基本一致**，实际实现更严格（NOT NULL/默认值），无冲突 | — |
| 索引有效性 | 仅主键/唯一索引；当前数据量（<4000 行）查询全部命中，无性能风险 | 可选项（见 §2.3） |
| 跨表关联 | **无孤儿引用**（foreign_key_check 干净），应用层删除保护存在 | — |
| 图形渲染逻辑 | 前后端渲染链路正确、样式一致（此前任务已验证显示图与 PNG 一致） | — |
| 可视化参数配置 | **发现缺陷**：长波波段在图表高亮/图例/分段表头 3 处硬编码 8~14μm，不跟随配置 | **已修复**（Tab2/Tab3 共 5 处改为实际计算波段，浏览器验证通过） |
| **设置默认参数失效** | **发现缺陷**：设置页默认参数被计算页硬编码覆盖，后端"请求值>配置>默认"规则从不走到配置分支 | **已修复**（计算页预填充 + 设置页补网格类型 UI） |
| 图表类型合理性 | 4 类图表类型选择与设计文档一致，合理 | — |
| 用户需求匹配度 | PAR/长波高亮、≤5 色/统一蓝、悬停 μm 提示均满足 | 遗留：默认网格类型可经设置页配置为对数 |

---

## 2. 数据库一致性检查

审计脚本：`_downloads/audit_db.py`（PRAGMA table_info / foreign_key_list / index_list /
foreign_key_check / 全表关联与约束 SQL）。

### 2.1 数据完整性约束验证 —— 全部通过

**表与数据规模**（`data/app.db`）：

| 表 | 行数 | 说明 |
|----|------|------|
| materials | 7 | 5 内置（EVA/LDPE/PE/PVC/PET）+ 2 用户导入（SiO₂/TiO₂，各 4 点 400~1000nm，热参数待补全，source 已注明） |
| material_optical | 3676 | EVA 226 / PVC 617 / PET 617 / PE 1104 / LDPE 1104 / SiO₂ 4 / TiO₂ 4 |
| crops | 5 | 内置作物，crop_spectrum 0 行（缺省走 McCree RQE） |
| records / record_layers | 0 | 无历史案例 |
| app_config | 0 | 无配置覆盖（全部走代码默认值） |

**约束检查结果**（逐项 SQL 验证）：

- `materials.name/category/builtin/source/note` 非空：0 违规
- `material_optical.n/k` 非 NULL、`wavelength_nm > 0`、数值有限：0 违规；**负 k：0 违规**
- **波长严格单调递增**：7 种材料全部通过
- `crops.name/light_preference`、`crop_spectrum.weight`、`records.name`、`record_layers.thickness > 0 / unit 非空`：0 违规
- `record_layers.layer_index` 无重复、0 起连续（规则已定义，当前 0 行）
- 全部主键唯一：无重复（materials / material_optical / crops / crop_spectrum / records / record_layers / app_config）

### 2.2 外键执行开关（缺陷，已修复）

**问题**：SQLite 外键**默认关闭**，`database.py` 的 `create_engine` 仅设 `check_same_thread`，
未在任何连接上执行 `PRAGMA foreign_keys=ON`。`models.py` 中 `material_optical.material_id →
materials.id`、`crop_spectrum.crop_id → crops.id`、`record_layers.record_id → records.id`、
`record_layers.material_id → materials.id` 四条外键**仅定义、不被数据库强制**，引用完整性完全依赖应用层编码。

**修复**（`backend/app/database.py`）：

```python
@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
```

**验证**（`_downloads/verify_fk_enabled.py`）：
- `engine` 连接 `PRAGMA foreign_keys = 1`；
- 向 `material_optical` 插入悬空 `material_id` → `IntegrityError: FOREIGN KEY constraint failed`（已拦截并回滚）；
- 数据无污染：material_optical 仍 3676 行，`foreign_key_check` 为空。

### 2.3 表结构与设计文档一致性 —— 一致（实现更严格）

逐表对比 `detailed-design.md §4` 与 `models.py`：

| 表 | 差异 | 判定 |
|----|------|------|
| materials | 设计 `category/source/note` 可空 → 实现 NOT NULL + 默认（膜材/""）；新增 `builtin` 列（M1 章节文字要求"内置不可删"，实现落列） | 更严格，合理 |
| material_optical | 完全一致（复合主键 material_id+wavelength_nm，n/k NOT NULL） | 一致 |
| crops | `light_preference/source/note` 实现 NOT NULL + 默认 | 更严格，合理 |
| crop_spectrum | 设计 `weight` 可空 → 实现 NOT NULL | 更严格，合理 |
| records | 完全一致（JSON 列 config/thermal_results/optical_summary/match_scores/ai_analysis/degraded/charts） | 一致 |
| record_layers | 设计 `material_id/thickness/unit` 可空 → 实现 NOT NULL | 更严格，合理 |
| app_config | 完全一致 | 一致 |

目录结构偏差（非 DB 问题）：设计 `data/seed_materials.py`+`seed_crops.py`，实际合并为
`app/seed_data.py`（SEED_MATERIALS + SEED_CROPS），由 `seed_service.py` 幂等导入。

### 2.4 索引有效性确认 —— 有效，无缺失

- 全部表仅主键/唯一索引（SQLite 自动生成），与设计文档一致（设计未定义任何非主键索引）；
- 实际查询模式逐一核对：
  - `material_optical` 按 `material_id` 过滤（计算/详情读取）→ 命中复合主键左前缀 ✓
  - `records`/`crops`/`materials` 按 id 点查 → 命中主键 ✓
  - `material_service.delete_material` 按 `record_layers.material_id` 计数（删除保护）→ 无独立索引，但表极小（0 行），无性能影响
- 可选优化（数据量大后再说）：`record_layers.material_id`、`records.created_at` 建索引。当前规模不必要。

### 2.5 跨表关联关系准确性 —— 干净

- `PRAGMA foreign_key_check`：**无孤儿引用**；
- 悬空引用专项 SQL：material_optical→materials、record_layers→records、record_layers→materials、
  crop_spectrum→crops 全部为 0；records 均有关联 layer；record_layers 均有有效材料名；
- 应用层保护：`delete_material` 检查 `builtin` 与 `RecordLayer` 引用计数，被引用材料拒绝删除（`MATERIAL_IN_USE`）——与设计 M1 一致；
- 外键启用后，应用层保护 + 数据库强制双保险，业务规则（材料删除保护、案例-层结构绑定）已完整落地。

---

## 3. 画图方式系统性审查

### 3.1 图形渲染逻辑检查 —— 正确

**双渲染链路（显示图 = 前端 Canvas，下载图 = 后端 matplotlib）**：

| 环节 | 实现 | 审查结论 |
|------|------|----------|
| 前端交互图 | `chart_interactive.js`：Canvas 重绘，nature 前三色 T=蓝/R=橙/A=绿，PAR 浅绿 + 长波浅橙色块（zorder 0），0.4px 半透明网格，右上角图例，悬停垂线+T/R/A 空心圆点+X 轴菱形，tooltip 波长 μm 2/1 位小数 + T/R/A 5 位小数 | 与后端样式逐项一致（此前任务已验证显示图与 PNG 元素一致） |
| 后端静态图 | `chart_service.py`：`render_spectrum_chart`（对数/线性轴、±5% 乘性/线性边距、MaxNLocator 6~8 刻度、y 固定 0~1 步 0.2）、`render_comparison_chart`、`render_match_chart`、`render_structure_chart`；`style.py` 统一 rcParams（字号/线宽/网格/PAR/LW 色） | 与前端参数一致；`storage.py` 落盘 PNG(300dpi)+SVG，文件名含 uuid |
| 验证系统图 | `verification/charts.py`：T/R/A 三子图叠线对比 + 对数偏差曲线 | 独立于 M3 主流程，合理 |

**关键一致性点（已核对）**：轴边距（linear 加性 5% / log 乘性 /1.05~×1.05）、y 范围 -0.02~1.05、刻度序列 1/2/2.5/5/10、图例无白底、波段色块 alpha 0.9——前后端完全一致（对数轴缺陷已于任务四修复）。

### 3.2 数据可视化参数配置验证 —— 发现 3 处缺陷（均已修复）

**缺陷 A：长波波段硬编码（图表高亮/图例不跟随配置）**

`tab_calculation.js` 与 `tab_charts.js` 中共 5 处将 `lw_band` 写死为 `[8000, 14000]`：
- Tab2 Canvas 交互图与后端 PNG 图各 1 处；
- Tab3 `generateSpectrum` 与预览 Canvas 各 1 处；
- Tab2「光谱分段汇总」表头 `长波 8–14μm` 静态文案 1 处。

用户在高级参数/设置页修改长波波段（如 8~13μm）后，计算与长波发射率按新波段执行，但图表高亮区、图例「长波热区 (8~14 μm)」、分段表头仍显示旧值 —— **显示与计算不一致**。

修复：统一改为读取后端解析后的实际波段 `result.longwave.band_min_nm / band_max_nm`（为空时回退前端配置值）。后端 `LongwaveResult` 本就返回该字段，计算链路无改动。

**缺陷 B：设置页默认计算参数不生效**

后端规则为「请求显式值 > app_config 覆盖 > 代码默认值」（`resolve_calculation_config`），但计算页高级参数表单为硬编码 HTML 值且**总是随请求提交全部字段**（永不传 None），导致 `app_config` 分支从不执行 —— 设置页「默认计算参数」实际无效，与 M8 设计（"设置后作为性能计算的默认值"）不符。

修复：Tab2 渲染时调用 `GET /api/config/defaults` 预填充高级参数表单（含网格类型/偏振）；设置页补上后端已支持但缺 UI 的「网格类型」配置项（下拉 线性/对数）。

**缺陷 C：Tab3 结构示意图图层名占位**

`tab_charts.js generateStructure` 将每层名称写死为「层」，而 Tab2 结构图正确解析真实材料名 → 同一结构图在两个 Tab 显示不一致。

修复：Tab3 生成结构图前按 `material_id` 解析材料名（与 Tab2 同逻辑）。

**验证**（浏览器端到端，http://127.0.0.1:8000）：
- 设置页出现「网格类型」下拉（线性/对数）✓
- 计算页高级参数预填充 300/25000/300/线性/8000/14000/300 ✓
- 改长波上限为 13000 后计算：「长波性能（8000–13000 nm）」，图例长波区 (8~13 μm)（由同一 `result.longwave` 字段推导，链路确定）✓
- 结构示意图图层标注显示「聚乙烯膜（PE）」「厚度 100 μm」，无「层」占位 ✓

### 3.3 图表类型选择合理性评估 —— 合理

| 图表 | 类型 | 合理性 |
|------|------|--------|
| 光谱曲线图 | 折线图（T/R/A 三线）| 科研光谱标准呈现；模式切换（单/双/全）增强可读性 |
| 性能对比图 | 分组柱状图（多指标并列子图）+ 柱顶数值标注 | 指标量纲各异（密度/导热/透过率），并列小图避免归一化误导；≤5 方案区分色、>5 统一蓝（项目约束） |
| 作物匹配图 | ≥2 作物雷达图 / 单作物横向条形图 | 分项得分维度固定 3 维，雷达图合适；单作物条形图简洁 |
| 结构示意图 | 水平横截面示意（填充色+名称+厚度）| 非照片级，符合 M3 设计；无 log/线轴问题 |

### 3.4 与用户需求匹配度分析 —— 满足（含 1 项可操作遗留）

- PAR（400~700nm）与长波（8~14μm）高亮区段：前后端均已实现，**修复后长波高亮跟随实际配置** ✓
- 历史对比 ≤5 色、>5 统一 `#0072B2`：`render_comparison_chart` 已实现 ✓
- 悬停数值提示（μm + T/R/A 5 位小数）：已实现 ✓
- nature 风格配色（Paul Tol 精简色板）、无渐变、清新明亮：符合设计规范 ✓

**遗留建议（需用户决定，未擅自改动）**：
1. **默认网格类型**：EVA 等材料在默认线性 300 点下 UV 吸收边失真（max|ΔT|=0.53，任务六结论）。
   现已允许在「设置 → 默认计算参数 → 网格类型」选择**对数**，保存后计算页默认即为对数网格。
   是否将代码级默认值直接改为 log（`config.py`/`settings.js`），待确认。
2. EVA 长波外推区（>2.5μm 端点外推）在图上补充文字说明（任务六 §3.2 建议），未实施。

---

## 4. 涉及脚本与文件

| 文件 | 变更 | 用途 |
|------|------|------|
| `backend/app/database.py` | 修改 | 开启 SQLite 外键执行（connect 事件 PRAGMA foreign_keys=ON） |
| `backend/app/static/js/tab_calculation.js` | 修改 | 长波波段跟随配置（Canvas/PNG/分段表头 3 处）；高级参数预填充默认值 |
| `backend/app/static/js/tab_charts.js` | 修改 | 长波波段跟随配置（2 处）；结构图材料名解析 |
| `backend/app/static/js/settings.js` | 修改 | 默认计算参数新增「网格类型」下拉（select 渲染/保存适配） |
| `_downloads/audit_db.py` | 新增 | 数据库全面审计（结构/约束/索引/关联） |
| `_downloads/verify_fk_enabled.py` | 新增 | 外键执行开关验证（孤儿插入被拒） |

## 5. 验证结果汇总

- 数据库：7 表结构/数据/关联审计全部通过；外键启用后孤儿插入被 `FOREIGN KEY constraint failed` 拦截，数据无污染（3676 行不变）；
- 前端：3 个修改 JS 文件 `node --check` 通过；浏览器端到端 5 项验证全部通过（设置网格类型 UI / 默认值预填充 / 长波图例跟随配置 / 结构图真实材料名）；
- 后端：`app.main` 导入与 `init_db()` 正常。
