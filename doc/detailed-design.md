# 复合薄膜性能计算网页 — 详细设计文档（detailed-design.md）

> 版本：v1.0
> 日期：2026-08-06
> 依据需求文档：`doc/proposal.md`（v1.0）
> 状态：待评审

---

## 1. 文档目的与范围

本文档依据需求文档，将系统划分为**可独立开发、独立测试**的模块，明确各模块的：
- 功能边界与职责
- 数据结构与算法设计
- 对外接口（REST API）定义
- 依赖关系与独立性说明
- 单元测试 / 接口测试要点

---

## 2. 技术选型（已确认）

| 项 | 选型 | 说明 |
|----|------|------|
| 后端框架 | FastAPI | 自带 OpenAPI 接口文档、Pydantic 数据校验 |
| Web 服务器 | Uvicorn | FastAPI 官方推荐 ASGI 服务器 |
| 数据库 | SQLite（本地单文件） | 经 `sqlite3` 或 SQLAlchemy 访问 |
| ORM | SQLAlchemy 2.x | 便于模型管理与迁移 |
| 前端 | 纯原生 HTML/CSS/JS | 单页应用式布局，无构建工具链 |
| 图表 | matplotlib + seaborn | 遵循 nature-skill 制图规范，输出 PNG/SVG |
| PDF 导出 | WeasyPrint | HTML → PDF，中文排版支持好 |
| Word 导出 | python-docx | 生成可编辑表格与文本 |
| 数值计算 | NumPy | 矩阵运算、光谱插值 |
| AI 接口 | DeepSeek API（OpenAI 兼容） | requests 或 openai SDK 调用 |
| 设计规范 | impeccable | 清新明亮、避免渐变与高饱和 |

---

## 3. 总体架构

```
┌──────────────────────────────────────────────────────────────┐
│  浏览器（纯原生 HTML/CSS/JS 前端，单页）                        │
│  Tab1材料库 | Tab2计算 | Tab3图表 | Tab4历史对比 |              │
│  Tab5作物匹配 | Tab6AI分析 | Tab7报告 | 设置(密钥/参数)         │
└───────────────▲──────────────────────────────────────────────┘
                │ REST API（JSON，图表返回 base64/路径）
┌───────────────┴──────────────────────────────────────────────┐
│  FastAPI 后端（app/）                                         │
│  ├─ api/       接口层：参数校验、路由，不包含业务逻辑           │
│  ├─ services/  业务层：组合算法与数据，供 api 调用              │
│  ├─ algorithms/ 纯算法层：TMM/S-matrix/热混合/McCree等         │
│  ├─ data/      内置种子数据（材料/作物）                       │
│  ├─ storage/   本地文件存储：图表文件、导出报告                 │
│  └─ static/    前端静态资源                                    │
│         ▼                                                      │
│  SQLite（app.db）+ 文件系统（charts/、reports/）               │
└──────────────────────────────────────────────────────────────┘
```

### 3.1 分层原则与模块独立性
- **依赖单向**：`api → services → algorithms →（DB/文件）`，禁止反向依赖。
- **纯算法层（algorithms）**：不依赖数据库与 Web，输入/输出均为普通 Python 数据结构，可完全脱离 Web 进行单元测试（如直接测 TMM 单层结果与理论值比较）。
- **业务层（services）**：依赖算法层与数据库，输入/输出为领域对象（Pydantic 模型），可用测试数据库独立测试。
- **接口层（api）**：只做参数校验与响应序列化，配合 FastAPI TestClient 做接口测试。
- 前端各 Tab 对应独立 JS 模块，通过 fetch 调用各自 API，互不耦合。

### 3.2 目录结构

```
tmm-calculater-webpage/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI 入口、挂载静态、注册路由
│   │   ├── config.py                # 应用配置（路径、默认参数、DeepSeek 模型名）
│   │   ├── database.py              # SQLite 连接与会话管理
│   │   ├── models.py                # SQLAlchemy 表模型
│   │   ├── schemas.py               # Pydantic 请求/响应模型
│   │   ├── api/                     # 路由层（每个模块一个文件）
│   │   │   ├── materials.py         # M1
│   │   │   ├── calculation.py       # M2
│   │   │   ├── charts.py            # M3
│   │   │   ├── records.py           # M4
│   │   │   ├── crops.py             # M5（作物库 CRUD）
│   │   │   ├── matching.py          # M5（匹配计算）
│   │   │   ├── ai.py                # M6
│   │   │   └── report.py            # M7
│   │   ├── services/
│   │   │   ├── material_service.py  # M1
│   │   │   ├── calculation_service.py # M2（编排热+光学计算）
│   │   │   ├── chart_service.py     # M3
│   │   │   ├── record_service.py    # M4
│   │   │   ├── matching_service.py  # M5
│   │   │   ├── ai_service.py        # M6
│   │   │   └── report_service.py    # M7
│   │   ├── algorithms/
│   │   │   ├── tmm.py               # TMM 核心（含稳定性检测）
│   │   │   ├── smatrix.py           # S-matrix 兜底
│   │   │   ├── incoherent.py        # 无干涉近似兜底
│   │   │   ├── mixing.py            # 热性能混合（串联热阻+加权）
│   │   │   ├── kirchhoff.py         # 长波发射率/吸收率
│   │   │   ├── interpolation.py     # 光谱数据插值（线性/样条）
│   │   │   ├── mccree.py            # McCree RQE 曲线常量与积分
│   │   │   └── matching_algo.py     # 作物匹配评分算法
│   │   ├── data/
│   │   │   ├── seed_materials.py    # 内置材料（含 n/k 光谱 + 来源标注）
│   │   │   └── seed_crops.py        # 内置作物（含来源标注）
│   │   └── static/                  # 前端
│   │       ├── index.html
│   │       ├── css/style.css
│   │       ├── js/（api.js、ui.js、各Tab模块 js）
│   │       └── assets/（Logo 等）
│   ├── tests/
│   │   ├── test_algorithms/         # 纯算法单元测试
│   │   │   ├── test_tmm.py
│   │   │   ├── test_smatrix.py
│   │   │   ├── test_mixing.py
│   │   │   ├── test_kirchhoff.py
│   │   │   └── test_matching_algo.py
│   │   ├── test_services/           # 业务层测试（临时 SQLite）
│   │   └── test_api/                # FastAPI TestClient 接口测试
│   ├── requirements.txt
│   └── run.py                       # 启动入口
├── data/                            # 运行时生成：app.db、charts/、reports/
└── doc/
    ├── proposal.md
    └── detailed-design.md
```

---

## 4. 数据库设计（SQLite）

### 4.1 materials（材料表）
| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| id | TEXT | PK | UUID |
| name | TEXT | NOT NULL | 材料名称 |
| category | TEXT | | 分类（膜材/基材/涂层等） |
| density | REAL | | 密度 kg/m³ |
| thermal_conductivity | REAL | | 导热系数 W/(m·K) |
| specific_heat | REAL | | 比热容 J/(kg·K) |
| source | TEXT | | 数据来源 |
| note | TEXT | | 备注 |
| created_at / updated_at | TEXT | | 时间戳 |

### 4.2 material_optical（材料光学常数，一行一个波长点）
| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| material_id | TEXT | PK, FK→materials.id | 材料 |
| wavelength_nm | REAL | PK | 波长（nm） |
| n | REAL | NOT NULL | 折射率 |
| k | REAL | NOT NULL | 消光系数 |

### 4.3 crops（作物表）
| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| id | TEXT | PK | UUID |
| name | TEXT | NOT NULL | 作物名称 |
| opt_temp_min / opt_temp_max | REAL | | 适宜温度区间 ℃ |
| humidity_min / humidity_max | REAL | | 适宜相对湿度 % |
| light_preference | TEXT | | 喜光/耐阴/中性 |
| source | TEXT | | 数据来源 |
| note | TEXT | | 备注 |
| created_at / updated_at | TEXT | | 时间戳 |

### 4.4 crop_spectrum（作物光合需求谱，可空）
| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| crop_id | TEXT | PK, FK→crops.id | 作物 |
| wavelength_nm | REAL | PK | 波长（nm） |
| weight | REAL | | 相对需求权重（默认用 McCree RQE） |

### 4.5 records（计算案例表）
| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| id | TEXT | PK | UUID |
| name | TEXT | NOT NULL | 方案名称 |
| created_at | TEXT | | 创建时间 |
| config | TEXT(JSON) | | 计算配置（入射角/波长范围/采样点/长波波段/黑体温度/匹配权重） |
| thermal_results | TEXT(JSON) | | 热性能结果 |
| optical_summary | TEXT(JSON) | | 光学汇总（长波发射率/吸收率、PAR、各波段均值） |
| match_scores | TEXT(JSON) | | 作物匹配结果 |
| ai_analysis | TEXT(JSON) | | AI 结论与追问记录 |
| degraded | TEXT(JSON) | | 使用的降级算法标记与原因（无降级则空） |
| charts | TEXT(JSON) | | 关联图表文件路径数组 |

### 4.6 record_layers（案例层结构）
| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| record_id | TEXT | PK, FK→records.id | 案例 |
| layer_index | INTEGER | PK | 层序号（0 起） |
| material_id | TEXT | FK→materials.id | 材料 |
| thickness | REAL | | 厚度 |
| unit | TEXT | | μm/nm/mm |

> 说明：**全光谱 T(λ)/R(λ)/A(λ) 数组不落库**（数据量大），保存时仅存 optical_summary；需要复现光谱时按 config+layers 重新计算。两两/汇总对比仅使用 summary 指标，避免存储与 I/O 膨胀。

### 4.7 app_config（配置键值表）
| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| key | TEXT | PK | 配置键 |
| value | TEXT | | 配置值（JSON 序列化） |

键包括：`api_key`（DeepSeek 密钥，加密存储）、`api_base`、`model`、`wavelength_min/max`、`sample_points`、`angle_incidence`、`lw_band`、`blackbody_temp`、`match_weights`、`energy_tol` 等。

---

## 5. 模块详细设计

> 模块划分与独立性：M0 为基础支撑模块，M1~M7 对应需求 F1~F7。每个模块列出：职责、输入/输出、依赖、内部设计、API、测试要点。

---

### M0 基础支撑层（共享）

**职责**：数据库访问、配置管理、光谱插值、统一错误与日志、内置种子数据。

**关键设计**：
- `database.py`：启动时建表；首次启动导入 `seed_materials.py` / `seed_crops.py` 种子数据（幂等：已存在则不重复插入）。
- `config.py`：默认计算参数常量；运行时覆盖值存 `app_config` 表。
- `interpolation.py`：材料 n/k 光谱按波长**线性插值**（n、k 各自插值），波长需单调递增；超出数据范围时报"数据不足"并交给降级逻辑。
- 统一异常：自定义 `AppError(code, message_zh)`，API 层捕获后返回 `{"code": ..., "message": "中文提示"}`；日志记录英文堆栈。
- **密钥安全**：DeepSeek `api_key` 使用本机密钥文件 + 简单对称加密（如 `cryptography` Fernet）落库；日志与任何导出内容一律脱敏（只显示 `sk-***abcd`）。

**独立性**：仅依赖第三方库与 SQLite，无业务耦合。
**测试要点**：建表/种子导入幂等、插值正确性（线性插值对比手算值）、异常包装。

---

### M1 材料库模块（对应 F1）

**职责**：材料 CRUD、光学常数管理（手动/批量粘贴/CSV 导入）、检索、删除保护。

**输入/输出**：
- 输入：材料字段 + 光学数据（`[λ, n, k]` 列表或 CSV 文件）
- 输出：材料列表/详情；导入报告（成功条数、失败行及原因）

**内部设计**：
- `material_service.py`：校验 → 写 materials + material_optical（事务）；删除前检查是否被 records.record_layers 引用，被引用则拒绝并提示。
- CSV 格式约定：第一行为表头 `wavelength_nm,n,k`（支持 `λ(nm),n,k` 等别名），按行解析，非法行跳过并计入报告；CSV 未提供的材料热参数需在界面补填。
- 内置材料不可物理删除（标记 `builtin=1`，可复制为自定义后再改），保护样例数据。

**API**：
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/materials?keyword=&category= | 列表/检索 |
| POST | /api/materials | 新增（含光学数据数组） |
| GET | /api/materials/{id} | 详情（含光学数据） |
| PUT | /api/materials/{id} | 编辑 |
| DELETE | /api/materials/{id} | 删除（被引用则 409） |
| POST | /api/materials/import | CSV 导入（multipart） |
| GET | /api/materials/import/template | 下载导入模板 |

**独立性**：仅依赖 M0。**测试要点**：CRUD 幂等与校验（必填字段/厚度>0 校验归属 M2，此处校验密度/导热/比热/光学数据完整性）、CSV 导入正反例、删除保护。

---

### M2 性能计算模块（对应 F2，核心）

**职责**：给定层结构与配置，计算热性能 + 光学性能，含算法降级链。

**输入/输出**：
- 输入：`layers: [{material_id, thickness, unit}]`、`config`（入射角、波长范围、采样点数、长波波段、黑体温度）
- 输出：`CalculationResult`
  - `thermal`: 总厚度、密度、比热容、导热系数（附各层明细）
  - `optical`: 波长数组、T/R/A 数组、`degraded` 标记
  - `longwave`: 发射率 ε、吸收率 α、所用波段与黑体温度
  - `par`: PAR 加权/平均透过率
  - `spectral_summary`: 紫外/可见/近红外/长波分段均值

**内部设计**：
1. 参数校验：层数 1~10、厚度 > 0、材料存在且光学数据覆盖目标波长区间。
2. `mixing.py`（热性能）：
   - 总厚度 d = Σd_i
   - 密度 ρ = Σ(d_i·ρ_i)/d；比热容 c = Σ(d_i·c_i)/d
   - 导热系数：1/k = Σ(d_i/k_i)/d（串联热阻）
   - 单位统一换算为 μm 计算，结果附原始单位。
3. 光学计算管线（`calculation_service.py` + `algorithms/`）：
   - 波长网格：默认 300nm~25μm，采样点 300（默认），线性或对数均匀（默认线性，可配置）。
   - 每波长取各层 n/k（插值）；层复折射率 ñ = n + ik。
   - 首选 `tmm.py`：
     - 垂直入射：s/p 退化，直接用 Fresnel 界面矩阵 + 传播矩阵。
     - 斜入射（高级选项）：区分 TE/TM，入射角默认 0°。
     - **稳定性自检**（每波长）：结果有限、0≤T,R,A、|R+T+A−1| ≤ energy_tol（默认 0.5%）；任一违反 → 标记该波长降级。
   - 降级链（按波长或整段触发）：
     1. `smatrix.py`（Redheffer 星积）重算整段；
     2. 仍失败 → `incoherent.py`（无干涉功率组合近似）；
     3. 光学数据缺失/仍失败 → 返回明确错误提示，不静默。
   - `degraded` 结果中记录：触发条件（如"波长 8000nm 能量守恒偏差 1.2%"）、采用算法、最终标记。
4. 长波发射率（`kirchhoff.py`）：
   - 用降级链算出的 A(λ) 在长波段（默认 8~14μm）采样；
   - 黑体权重 B(λ,T)（普朗克公式，T 默认 300K 可配）；
   - ε = Σ A(λ)B(λ,T)Δλ / Σ B(λ,T)Δλ；α = ε（基尔霍夫定律）。
5. PAR：PAR 段 400~700nm 内（McCree RQE 加权 → `T_PAR_w`）与简单平均 `T_PAR` 同时输出。

**API**：
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/calculation | 执行计算（不入库），返回完整结果 |
| POST | /api/calculation/validate | 仅校验结构（不计算），供前端实时提示 |

**独立性**：依赖 M0、M1（读材料）。算法层（tmm/smatrix/mixing/kirchhoff）完全独立。
**测试要点**：
- TMM 单层：与解析 Fresnel 公式理论值对比（误差 < 1e-6）；已知三层膜用例与参考文献值对比。
- 能量守恒：随机多层 stack 上 |R+T+A−1| < tol。
- 兜底触发：构造高入射角 / 强吸收厚层用例，验证自动降级到 S-matrix 且结果有限、守恒。
- 混合公式：两层的加权与串联热阻手算对比。
- 长波发射率：黑体温度 300K 下全反射层 ε→0、全吸收层 ε→1 边界验证。

---

### M3 科研图表生成模块（对应 F3）

**职责**：4 类科研图表生成，输出 PNG（300dpi，报告用）与 SVG（网页展示用），遵循 nature-skill 制图规范。

**输入/输出**：
- 输入：计算结果 / 对比数据 / 匹配数据 / 层结构（由调用方传入领域对象，或 record_id）
- 输出：图表文件（写入 `data/charts/`）+ 访问 URL/base64

**内部设计**（`chart_service.py` + matplotlib）：
- 统一样式：坐标轴粗细、字号（轴 10.5pt，标题 12pt）、线条配色（nature 风格色板）、图例、网格（细、半透明）；PAR 区段用浅色背景高亮，长波区段用另一色背景高亮。
- 图表类型：
  1. **光谱曲线图**：x=波长（nm，log/线性可选），y=T/R/A 三曲线；高亮 PAR、长波段；标注关键点（如 PAR 均值、发射率）。
  2. **性能对比图**：分组柱状图，比较 ≥2 方案的关键指标（导热、发射率、PAR 透过率等，自动归一化双轴或并列小图）。
  3. **作物匹配图**：雷达图（各作物匹配分项：光谱/温度/湿度）或横向条形图（综合得分排名）。
  4. **结构示意图**：matplotlib 绘制多层横截面（不同材料不同填充色+标注材料名与厚度），非照片级示意。
- 中英文标注：图表文本走 `i18n` 文案表（zh/en），由请求参数 `language` 决定；字体按 M7 字体规则回退（宋体兜底）。
- 文件命名：`chart_{type}_{uuid}.png|.svg`。

**API**：
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/charts/spectrum | 光谱曲线图 |
| POST | /api/charts/comparison | 性能对比图 |
| POST | /api/charts/match | 作物匹配图 |
| POST | /api/charts/structure | 结构示意图 |

请求体携带计算数据或 record_id；响应 `{files: [{type, format, url}]}`。

**独立性**：依赖计算结果数据（纯数据结构即可），不依赖 DB（除按 record_id 取数）。
**测试要点**：4 类图表均能生成且文件非空、SVG 可解析；中英文字体不报缺字警告；图例/高亮区段存在。

---

### M4 记录与历史对比模块（对应 F4）

**职责**：计算案例保存/管理、两两对比、多记录汇总对比。

**输入/输出**：
- 输入：计算上下文（layers+config+results）或 record_id 集合
- 输出：对比表数据 + 对比图

**内部设计**：
- 保存：`POST /api/records` 接收前端传来的计算上下文（与 M2 输出一致），落库 records + record_layers + optical_summary（全光谱不落库，见 §4.6 说明）。
- 重命名/删除：删除同时清理其关联图表文件（仅删除本记录生成的文件）。
- 对比指标集（公共指标表）：总厚度、密度、比热容、导热系数、长波发射率、长波吸收率、PAR 平均透过率、PAR 加权透过率、紫外/可见/近红外/长波平均透过率、匹配最佳作物与得分。
- 两两对比：服务端取出两条记录 summary → 返回并排表格（差异值/差异百分比列）+ 调用 M3 生成对比图。
- 汇总对比：多记录 summary → 指标矩阵表（行=记录，列=指标），支持按某指标排序；汇总对比图（分组柱状/热力图）。

**API**：
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/records | 保存案例 |
| GET | /api/records?keyword= | 列表（含 summary 摘要） |
| GET | /api/records/{id} | 详情（含层结构，可重算全光谱） |
| PUT | /api/records/{id} | 重命名 |
| DELETE | /api/records/{id} | 删除 |
| POST | /api/records/compare/pair | 两两对比（body: [id1,id2]） |
| POST | /api/records/compare/multi | 汇总对比（body: [ids] 或全部） |

**独立性**：依赖 M0、M3（对比图）。**测试要点**：保存/重命名/删除 CRUD；两两对比数值正确；多记录排序；删除引用清理。

---

### M5 作物匹配模块（对应 F5）

**职责**：作物库 CRUD + 匹配评分（光谱匹配 + 环境适应性，含三级兜底）。

**输入/输出**：
- 输入：计算结构（layers+config）或计算结果对象
- 输出：每个作物的 `{crop_id, name, spectral_score, env_score, total_score, evaluated: [光谱,温度,湿度]}` 列表

**内部设计**（`matching_algo.py`）：
1. 光谱匹配（主算法）：
   - 需求谱：作物自定义 `crop_spectrum`；缺省用内置 **McCree RQE 曲线**（`mccree.py` 存 400~700nm 离散点，软件内插）。
   - `T_PAR_w = ∫RQE(λ)T(λ)dλ / ∫RQE(λ)dλ`（λ 覆盖 400~700）。
   - 贴合度：对 T(λ) 与需求谱做**加权余弦相似度**（0~1），映射 0~100 分。
2. 环境适应性：
   - 温度：膜的长波发射率 ε 影响夜间保温（ε 高 → 夜间散热快）。设"夜间保温指数" ∝ (1−ε)；结合作物 `opt_temp_range` 计算区间适配得分（落在区间内 100 分，超出按距离线性衰减）。
   - 湿度：膜阻湿（导热/结构相关）暂以用户配置的湿度适应性基线分 + 作物 `humidity_range` 区间得分为主（不作为强物理模型，见 §7 备注）。
   - 温度、湿度得分各占环境分 50%。
3. 综合：`total = w_spec·spectral + w_env·env`，默认各 50%，权重可配置。
4. **三级兜底**（数据缺失）：
   - 无自定义谱 → 用 RQE 默认谱（仍为完整评分）；
   - 仅 `light_preference` → PAR 简单平均透过率按阈值评分（喜光 ≥80%、耐阴 ≥50%、中性 ≥65%，可配）；
   - 缺温/湿区间 → 对应子项记"未评估"，total 按已评估子项归一化；
   - 完全无参数 → 标记"数据不足，无法评估"，不参与排序。

**API**：
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/crops | 作物列表 |
| POST | /api/crops | 新增作物（可含需求谱） |
| PUT | /api/crops/{id} | 编辑 |
| DELETE | /api/crops/{id} | 删除 |
| POST | /api/match | 对给定计算结构执行匹配（body: layers+config 或 record_id） |

**独立性**：依赖 M0、M2（结果）、M1（材料）。匹配算法本身独立可测。
**测试要点**：McCree 加权积分正确性；贴合度边界（T≡0 → 0 分；T≡1 → 100 分）；三级兜底各分支；权重配置生效。

---

### M6 DeepSeek AI 分析模块（对应 F6）

**职责**：密钥管理、一键分析、追问对话。

**输入/输出**：
- 输入：计算结果摘要 + 匹配结果 + 用户追问（可选）
- 输出：分析文本（Markdown）与对话记录

**内部设计**（`ai_service.py`）：
- 密钥：`app_config.api_key`（加密存储），界面输入时只回显掩码。
- 调用：OpenAI 兼容接口 `POST {api_base}/chat/completions`，模型默认 `deepseek-chat`（可配置）。用 `openai` SDK 或 requests，设置超时（默认 60s）。
- 上下文构建：将结构化结果压缩为文本摘要（关键指标表 + 光谱特征 + 匹配排名），拼入 system 提示词（限定"基于数据客观分析，不编造数值；中文/英文按请求语言"）+ user 消息。
- 一键分析：`POST /api/ai/analyze`，body 含计算结果+匹配结果，返回分析文本，记录到 `records.ai_analysis`。
- 追问：`POST /api/ai/chat`，body 含 record_id（或计算结果）+ 历史消息数组 + 新问题；服务端把计算结果摘要作为系统上下文固定注入，追加历史与问题。
- 错误分类提示：无密钥 / 401（密钥无效）/ 429（额度或限流）/ 网络错误 → 分别返回中文提示；AI 失败不影响其他模块。
- 免责声明：分析文本末尾固定追加"AI 分析由大模型生成，仅供参考，不构成专业建议。"（中/英对应文案）。

**API**：
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/config/api_key | 读取密钥状态（仅掩码+是否已配置） |
| PUT | /api/config/api_key | 保存/更新密钥 |
| POST | /api/ai/analyze | 一键分析 |
| POST | /api/ai/chat | 追问对话 |

**独立性**：依赖 M0（配置）、M2/M5（结果数据，以纯数据结构传入）。**测试要点**：密钥加解密往返、掩码显示；analyze/chat 参数校验；超时与错误映射（mock 网络层）。

---

### M7 报告生成模块（对应 F7）

**职责**：一键生成深度总结报告，导出 PDF / Word，支持中/英，字体回退宋体。

**输入/输出**：
- 输入：record_id（或当前计算上下文）+ `format`(pdf/docx) + `language`(zh/en)
- 输出：导出文件（`data/reports/`）+ 下载流

**内部设计**（`report_service.py`）：
- 报告内容模板（顺序）：
  1. 封面：标题、方案名、日期、语言；
  2. 方案信息：层结构与厚度表；
  3. 计算结果：热性能表 + 光学汇总表；
  4. 科研图表：嵌入 4 类图（PNG）；
  5. 作物匹配结果表；
  6. AI 分析结论与追问记录；
  7. 数据来源与参考文献列表。
- **双引擎**：
  - PDF：`WeasyPrint` 渲染 HTML 模板（含 CSS 分页、表格样式）；图片以绝对路径或 base64 内嵌。
  - Word：`python-docx` 生成（标题样式、表格、插入图片）。
- **语言**：zh/en 两套文案表（`i18n/zh.py`、`i18n/en.py`，键值映射），正文、表头、图注均按 language 取文案；用户输入内容（如方案名）原样保留。
- **字体规则**：
  - CSS 中声明字体栈：中文 `"SimSun", "Songti SC", serif`（宋体优先）；英文 `"Times New Roman", serif`；
  - WeasyPrint 若找不到字体 → 自动回退到 CSS 声明的下一候选；若导出抛字体错误 → 捕获后以**宋体（SimSun）**单一字体重新渲染；
  - Word 直接指定 `SimSun` 字体名（Word 侧由打开者本机字体解析）。
- 文件命名：`报告_<方案名>_<zh|en>_<YYYYMMDD>.<pdf|docx>`（Windows 非法字符清洗）。
- 引用数据缺失：如图表未生成，报告自动调用 M3 生成后再嵌入。

**API**：
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/report | 生成报告（body: record_id 或 layers+config+results、format、language），返回下载 URL |
| GET | /api/report/download/{filename} | 下载文件 |

**独立性**：依赖 M2/M3/M5/M6 的输出数据（或按 record_id 读取）。**测试要点**：zh/en 文案完整性（键无遗漏）；PDF 生成中文不报缺字；Word 文件可被 python-docx 重新打开并含表格；文件名清洗。

---

### M8 前端界面模块（对应全部 F 的交互）

**职责**：单页式界面，7 个 Tab + 设置区，调用各 API。

**结构**：
- `index.html`：顶部 Logo（唯一视觉焦点）+ 导航 Tab + 内容区；无框架，原生 DOM。
- `css/style.css`：impeccable 设计规范——清新明亮配色、无渐变、间距/行高规范、WCAG 对比度；响应式（桌面优先，窄屏可读）。
- `js/`：
  - `api.js`：统一 fetch 封装（错误弹窗、loading 状态）；
  - `ui.js`：Tab 切换、表单校验、toast 提示；
  - `tab_materials.js` / `tab_calculation.js` / `tab_charts.js` / `tab_records.js` / `tab_crops.js` / `tab_ai.js` / `tab_report.js` / `settings.js`：各模块独立逻辑，模块间不互相引用。

**关键交互**：
- Tab2 计算：层列表动态增删/排序/拖拽（原生实现），每层选择材料→读详情→厚度输入；点击计算→POST /api/calculation→展示结果卡片+图表区。
- Tab3 图表：选择图表类型→生成→SVG 预览、PNG 下载。
- Tab4 历史：列表+勾选→两两/汇总对比；保存当前计算入口。
- Tab7 报告：选择来源（当前计算/历史案例）、语言、格式→生成→下载。
- 设置区：API 密钥（掩码）、默认计算参数（入射角/采样点/长波段/黑体温度/匹配权重）。

**独立性**：纯前端，通过 HTTP 契约与后端解耦。**测试要点**：浏览器手动测试清单（各 Tab 主流程 + 错误提示 + 中英切换）。

---

## 6. 关键算法伪代码

### 6.1 TMM（垂直入射，含稳定性检测）
```
输入: layers=[(ñ_i, d_i)], λ, tol=0.005
n0=1.0(空气), ns=1.5(基材/出射介质,可配置)
逐波长:
  δ_i = 2π·ñ_i·d_i/λ
  传播矩阵 P_i = [[e^{jδ_i},0],[0,e^{-jδ_i}]]
  界面矩阵 D_{ab}=[[1,1],[ñ_a,-ñ_b]] (垂直入射)
  M = D_01^{-1}·(∏ P_i·D_{i,i+1}^{-1}·D_{i,i+1})·...  (标准连乘)
  r = M[1,0]/M[0,0], t = 1/M[0,0]
  R=|r|², T=Re(ns/n0)|t|², A=1-R-T
  检测: 若 not 有限 or R<0 or T<0 or A<-tol or |R+T+A-1|>tol → 标记 unstable
```

### 6.2 长波发射率（基尔霍夫 + 普朗克加权）
```
B(λ,T) = 2hc²/λ⁵ · 1/(e^{hc/(λkT)}-1)
ε = Σ_λ A(λ)·B(λ,T)/Σ_λ B(λ,T)   (λ∈[λ_lw_min, λ_lw_max], 默认8~14μm)
α = ε
```

### 6.3 作物匹配评分
```
spec_score = cos_sim_w(T_PAR_spectrum, demand_spectrum) * 100
env_score  = 0.5*temp_score + 0.5*humidity_score
temp_score = 区间内100分；超出按线性衰减
total      = w_spec*spec_score + w_env*env_score   (默认 0.5/0.5)
```

---

## 7. 设计说明与简化备注

1. **湿度适应性**：湿度与膜性能之间的物理关联尚无统一成熟模型，本设计采用"作物湿度区间适配 + 可配置基线"的简化评分，属**演示级近似**，在界面与报告中标注为"简化模型"。
2. **全光谱数据不落库**：避免单条记录数百 KB 的存储膨胀；历史详情需要时按记录结构与配置重算（结果可复现）。
3. **斜入射为高级选项**：默认垂直入射；斜入射仅实现 s/p 分解的 TMM，属扩展能力，不影响主流程。
4. **AI 结果可离线**：所有分析基于本机计算结果，网络失败时给出提示，不影响计算/图表/报告（报告中的 AI 章节可为空并注明"未生成 AI 分析"）。

---

## 8. 错误码约定

| code | 含义 | HTTP |
|------|------|------|
| VALIDATION_ERROR | 参数校验失败（中文提示含具体字段） | 422 |
| MATERIAL_NOT_FOUND / CROP_NOT_FOUND / RECORD_NOT_FOUND | 资源不存在 | 404 |
| MATERIAL_IN_USE | 材料被计算案例引用不可删除 | 409 |
| OPTICAL_DATA_INSUFFICIENT | 光学数据不覆盖目标波长 | 400 |
| CALCULATION_FAILED | 算法降级链全部失败 | 422 |
| AI_KEY_MISSING / AI_KEY_INVALID / AI_RATE_LIMIT / AI_NETWORK | AI 相关错误分类 | 4xx/502 |
| REPORT_FONT_FAILED | 字体缺失（已自动回退宋体时正常返回） | 200+warning |

响应统一格式：`{"code": "...", "message": "中文提示", "detail": {...}}`

---

## 9. 测试策略

| 层 | 方式 | 范围 |
|----|------|------|
| 算法层 | pytest 单元测试 | TMM/S-matrix 理论对比与守恒、混合公式、发射率边界、McCree 积分、匹配兜底分支 |
| 业务层 | pytest + 临时 SQLite | 各 service 的 CRUD/校验/降级编排 |
| 接口层 | FastAPI TestClient | 全部 REST API 正反例（本文档 API 表逐条覆盖） |
| 前端 | 浏览器手动清单 | 7 Tab 主流程 + 错误提示 + 中英切换 + 下载 |
| 集成 | 端到端手动 | 材料→计算→图表→保存→对比→匹配→AI→报告 全链路 |

**模块独立测试入口**：`pytest tests/test_algorithms -k "tmm or mixing"` 等按模块过滤；前端各 Tab 仅依赖对应 API 契约。

---

## 10. 实现顺序建议（依赖序，可并行）

1. **M0** 基础层（DB/配置/插值/种子数据）→ 全模块依赖
2. **M2 算法层**（tmm/smatrix/mixing/kirchhoff）→ 先于 service 层
3. **M1** 材料库（CRUD+导入）｜**M5 算法**（matching_algo）｜**M3** 图表 —— 可并行
4. **M2 service + M4** 记录与对比 → 依赖 1-3
5. **M5 service + M6** AI → 依赖 M2/M4
6. **M7** 报告 → 依赖 M2/M3/M5/M6
7. **M8** 前端 → 依赖各 API 定型后联调

---

## 11. 风险与后续事项

1. **内置 n/k 数据采集**：PE/PET/EVA 等在 refractiveindex.info 的覆盖波段可能与 300nm~25μm 不完全一致，缺失波段由插值或"数据不足→降级提示"处理，需在种子数据中逐条记录覆盖范围。
2. **WeasyPrint 在无网环境的中文字体**：首次运行需检测系统字体；缺失时按 §M7 规则回退宋体并提示。
3. **McCree 曲线离散化**：使用标准文献数据点，开发时提供来源截图/引用，避免口径争议。
4. **性能预算**：≤10 层 × 300 点 NumPy 向量化 TMM 单次 <1s；S-matrix 兜底 <1.5s；满足 <3s 目标。
