# 计算结果正确性验证系统 — 详细设计文档（detailed-design.md）

> 版本：v1.0
> 日期：2026-08-07
> 依据需求文档：`doc/proposal/test.md`（v1.0）
> 状态：待评审
> 关联文档：`doc/proposal.md`、`doc/detailed-design.md`

---

## 1. 文档目的与范围

本文档依据验证需求文档（test.md），将验证系统划分为**可独立开发、独立测试**的 5 个功能链模块（V1~V5）加一个编排入口，明确各模块的：

- 功能边界与职责
- 数据结构与算法设计
- 对外接口（CLI / 函数接口）
- 依赖关系与独立性说明
- 单元测试要点

**已确认的设计决策**（评审确认）：

| 决策项 | 结论 |
|--------|------|
| 运行入口 | 后端独立模块（`app/verification/`）+ CLI 命令行入口，不改网页 |
| 模块划分 | 按功能链划分 5 模块：V1 算例库 → V2 解析基准 → V3 参考基准接入 → V4 对比统计 → V5 报告生成 |
| 基准接入 | Python tmm 库为**可选依赖**（仅验证环境安装）；OpenFilters 基准数据以**静态 CSV 文件**存档 |
| 报告生成 | 独立轻量 HTML→PDF 流程（WeasyPrint），不复用业务报告引擎 |

**设计原则**（沿用项目约定）：
- 依赖单向：`runner → V1..V5`；模块间通过**纯数据对象**交互，禁止横向调用；
- 纯算法模块（V2/V3/V4）不依赖数据库与 Web，可脱离任何上下文直接单测；
- 代码遵循项目质量门禁：ruff（select 见 pyproject.toml）、mypy strict、pytest + coverage。

---

## 2. 总体架构

```
┌───────────────────────────────────────────────────────────────┐
│ CLI 入口：python -m app.verification.cli                        │
│  （子命令 run / list-cases / export-reference）                │
└───────────────────────────────▲───────────────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                │  V0 编排器 verification/runner.py │
                │  （加载算例 → 计算 → 比对 → 报告）    │
                └───┬───────┬───────┬───────┬───┘
                    │       │       │       │
        ┌───────────┴──┐ ┌──┴───────┴──┐ ┌──┴──────────────┐
        │ V1 算例库     │ │ V4 对比统计  │ │ V5 报告生成      │
        │ cases/       │ │ compare.py  │ │ report/         │
        └───────┬──────┘ └──────┬──────┘ └─────────────────┘
                │ 计算         ▲ 输入
        ┌───────┴──────────────┴──────┐
        │ 网页计算管线（复用 calculate()） │
        └───────┬──────────────┬──────┘
        ┌───────┴──────┐ ┌─────┴───────────┐
        │ V2 解析基准   │ │ V3 参考基准接入   │
        │ analytic.py  │ │ tmm_lib.py      │
        └──────────────┘ │ openfilters.py  │
                        └─────────────────┘
```

### 2.1 模块独立性与依赖矩阵

| 模块 | 依赖第三方库 | 依赖其他模块 | 是否可独立测试 |
|------|-------------|-------------|----------------|
| V1 算例库 | numpy | 无 | ✅ 纯数据定义与加载 |
| V2 解析基准 | numpy | 无 | ✅ 解析公式与手算值比对 |
| V3 参考基准接入 | numpy、（可选）tmm 库 | 无 | ✅ 封装与静态数据解析 |
| V4 对比统计 | numpy | 无（输入为纯数据） | ✅ 构造已知偏差数据验证 |
| V5 报告生成 | matplotlib、weasyprint | V4 输出结构 | ✅ 生成文件存在性校验 |
| V0 编排器 | argparse | V1~V5 | 仅做端到端冒烟测试 |

**关键约束**：V4 只依赖 V1 定义的公共数据结构（`ComparisonInput`），不依赖 V2/V3 具体实现——任何基准来源产出相同结构即可被比对。

### 2.2 与现有代码的关系

- **复用**：网页计算走现有 `calculation_service.calculate()`，确保"验证的就是用户用的"；配置读取复用 `config_service.get_config()`；PDF 渲染复用 `config.register_platform_libraries()` 与 WeasyPrint。
- **不侵入**：验证模块不修改现有 app 包中任何业务文件；新增依赖 `tmm` 仅出现在验证环境（见 §7），主程序 `requirements.txt` 不变。
- **存储**：验证报告输出到 `data/verification_reports/`（运行时生成），OpenFilters 静态基准数据存于 `app/verification/reference_data/`（随仓库存档）。

---

## 3. 目录结构

```
backend/app/verification/                  # 新增验证包
├── __init__.py
├── cli.py                    # V0：CLI 入口（argparse 子命令）
├── runner.py                 # V0：验证编排（加载算例→逐例计算→比对→报告）
├── common.py                 # 公共数据结构与常量（模块间唯一数据契约）
├── cases/
│   ├── __init__.py
│   ├── model.py              # V1：BenchmarkCase / CaseLayer / CaseConfig 模型
│   ├── builtin.py            # V1：内置算例 C1~C7 定义（静态数据）
│   └── loader.py             # V1：内置算例加载 + 数据库材料算例组合
├── reference/
│   ├── __init__.py
│   ├── analytic.py           # V2：解析基准（Fresnel 公式族）
│   ├── tmm_lib.py            # V3：Python tmm 库适配（可选依赖，缺失时报可读错误）
│   └── openfilters.py        # V3：OpenFilters 静态 CSV 基准数据加载与校验
├── compare.py                # V4：逐点比对、偏差统计、PASS/FAIL 判定
├── charts.py                 # V5：对比图生成（光谱叠图 + 偏差曲线）
└── report/
    ├── __init__.py
    ├── template.py           # V5：验证报告 HTML 模板（独立于业务报告模板）
    └── renderer.py           # V5：HTML→PDF 轻量渲染

backend/tests/test_verification/           # 新增测试（每模块独立）
├── test_common.py
├── test_cases.py             # V1
├── test_analytic.py          # V2
├── test_tmm_lib.py           # V3（tmm 未安装时跳过）
├── test_openfilters.py       # V3
├── test_compare.py           # V4
└── test_report.py            # V5
```

---

## 4. 公共数据结构（common.py）

模块间唯一数据契约，全部为不可变数据对象（frozen dataclass），保证模块可独立构造输入进行测试。

```python
# V1 → runner 的算例定义
@dataclass(frozen=True)
class CaseLayer:
    n: complex | None        # 内置常数复折射率（轨 A 算例）；数据库算例为 None
    k: float | None          # 冗余存 k，便于数据库算例
    material_name: str | None  # 数据库材料名；内置算例为 None
    thickness_nm: float

@dataclass(frozen=True)
class CaseConfig:
    n0: float = 1.0
    n_out: float = 1.5
    angle_deg: float = 0.0
    polarization: str = "s"   # "s" / "p"
    wavelength_min_nm: float = 300.0
    wavelength_max_nm: float = 25_000.0
    sample_points: int = 200
    grid_type: str = "linear"  # "linear" / "log"
    blackbody_temp_k: float = 300.0
    lw_band_min_nm: float = 8_000.0
    lw_band_max_nm: float = 14_000.0

@dataclass(frozen=True)
class BenchmarkCase:
    case_id: str             # "C1"~"C7" 或数据库算例生成 id
    name: str
    description: str
    config: CaseConfig
    layers: list[CaseLayer]
    tracks: frozenset[str]   # {"analytic"} / {"tmm_lib"} / {"openfilters"} 等
    expect_degrade: bool = False  # C7：期望触发降级链

# 基准来源 → runner 的统一光谱结果
@dataclass(frozen=True)
class SpectrumResult:
    wavelengths_nm: tuple[float, ...]
    transmittance: tuple[float, ...]
    reflectance: tuple[float, ...]
    absorptance: tuple[float, ...]

# V4 的输入与输出
@dataclass(frozen=True)
class ComparisonInput:
    case_id: str
    reference_name: str      # "analytic" / "tmm_lib" / "openfilters"
    web: SpectrumResult
    reference: SpectrumResult

@dataclass(frozen=True)
class PointDeviation:
    wavelength_nm: float
    rel_err_t: float         # 相对误差，定义见 V4
    rel_err_r: float
    rel_err_a: float
    energy_dev: float        # |R+T+A−1|

@dataclass(frozen=True)
class ComparisonSummary:
    reference_name: str
    t_pass_ratio: float      # 达标占比
    t_max_err: float
    r_pass_ratio: float
    r_max_err: float
    a_pass_ratio: float
    a_max_err: float
    energy_max_dev: float
    pass_: bool              # 综合判定
    failures: tuple[str, ...]  # 超标说明列表
```

> 约定：全光谱数组用 tuple（不可变、可哈希），与现有业务 schemas 的 list 区分；内部计算用 numpy，边界处转 tuple。

---

## 5. 模块详细设计

### V1 算例库模块（cases/）

**职责**：定义、加载、组合验证算例，输出 `BenchmarkCase` 列表。

**内部设计**：
- `model.py`：上述数据结构定义（§4）。
- `builtin.py`：内置算例 C1~C7（对应 test.md §5.1），全部静态声明：

| 编号 | 层结构 | 轨 | 说明 |
|------|--------|----|------|
| C1 | 无膜层（空气→玻璃 n=1.5） | A | 裸界面 |
| C2 | 单层 150nm 膜（n=1.5, k=0） | A | λ/4 干涉 |
| C3 | 单层 200nm 膜（n=2.0, k=0.1） | A | 吸收 |
| C4 | PE 100μm（数据库种子材料） | A+B | 典型棚膜单层 |
| C5 | PE 80μm + EVA 60μm | A+B | 典型棚膜双层共挤 |
| C6 | 3~5 层高低折射率交替（λ/4 设计） | A+B | 多层干涉 |
| C7 | 单层厚吸收层（n=1.5+5.0i, d=1mm） | A 定性 | 期望触发降级链 |

  - C4~C6 的材料引用**名称**而非光学数据，加载时从数据库实时取 n/k（见 loader），保证与线上数据一致；数据库缺少材料时，该算例报告"数据缺失"并跳过（不导致整体失败）。
  - C7 的 k 值取现有单元测试已验证会触发失稳的量级（`tmm_rt([1.5+5.0j], [1_000_000.0], ...)`），期望结果由 S-matrix/无干涉近似给出。

- `loader.py`：
  - `load_builtin_cases(db) -> list[BenchmarkCase]`：加载 C1~C7，C4~C6 解析数据库材料光学常数到 `CaseLayer`（n/k 以材料数据首点为基准的插值函数对象暂不引入——直接取算例波长网格，用 `interpolate_nk` 预插值为离散光谱，见 runner）。
  - `build_db_cases(db, max_combinations=8) -> list[BenchmarkCase]`：从种子材料（PE/LDPE/EVA/PVC/PET）两两/三层组合生成数据库算例，覆盖不同厚度与层数；输出在报告中列出组合明细。

**独立性**：仅依赖 numpy 与 `common.py`；不依赖 V2~V5。
**测试要点**：
- 内置算例数量、id 唯一、各算例层厚度为正、tracks 与算例设计一致；
- C7 的 `expect_degrade=True`；
- `build_db_cases` 在空数据库时返回空列表不抛错；材料缺失时算例被标记跳过。

---

### V2 解析基准模块（reference/analytic.py）

**职责**：实现教科书解析公式，为轨 A 算例提供"标准答案"光谱，与网页 TMM 结果做第一道比对。

**内部设计**（独立于 tmm.py 重写，避免同源错误）：
- `fresnel_interface(n0, n1, polarization, angle_deg) -> (r, t)`：单界面振幅系数（含斜入射 s/p 版本）；
- `fresnel_single_layer(n0, n1, n2, d, wavelength, polarization, angle) -> (R, T, A)`：单层膜公式（与现有 test_tmm.py 中解析公式同源，但作为正式基准实现）；
- `fresnel_multilayer(n_list, d_list, n0, n_out, wavelength) -> (R, T, A)`：多层无吸收膜递归推广（Characteristic matrix 独立实现，不调用 tmm.py）；
- `analytic_spectrum(case: BenchmarkCase, grid) -> SpectrumResult`：对轨 A 可解算例在网格上逐点计算；对 C7（强吸收）返回 `None` 表示"无解析解，走定性检查"。

**不支持的输入**：C7 与数据库吸收材料多层堆 → 返回 `None`，由 runner 跳过轨 A 比对（test.md §3.1 仅要求解析解覆盖教科书算例）。

**独立性**：仅依赖 numpy。
**测试要点**（对照手算值 / 现有已验证值）：
- 裸界面 R = 0.04（空气→玻璃）精确到 1e-12；
- C2 λ/4 膜与现有 `test_tmm.py` 中 `_fresnel_single_layer` 结果一致（1e-9）；
- 斜入射 s/p 与垂直入射在 θ=0 时一致；
- 无吸收层时 A ≡ 0（1e-12）。

---

### V3 参考基准接入模块（reference/tmm_lib.py、reference/openfilters.py）

**职责**：为轨 B 算例提供第二/第三基准——Python tmm 库实时计算 + OpenFilters 静态数据读取。

**3.1 Python tmm 库适配（tmm_lib.py）**
- `available() -> bool`：`importlib.util.find_spec("tmm")` 探测可选依赖；
- `coherent_tmm(pol, n_list, d_list, th_0, lam_vac) -> (R, T)`：封装 Byrnes 库 `coherent_tmm`，约定：
  - 入射介质 n0=1.0、出射介质 n_out 由 `coherent_tmm` 的 `c_list`/`d_list` 末元素承载（Python tmm 库**不支持自定义出射介质折射率**，默认取末层之后 1.5——对 C4~C6 等空气出射算例，将出射介质折射率按网页配置 n_out 映射：库仅能接受入射介质与各层，出射介质视作"出射半无限介质"参数，需在文档标注此差异）；
  - 吸收率 A = 1 − R − T；
- `spectrum(case, grid) -> SpectrumResult`：逐波长调用；角度单位换算（库用弧度）；s/p 分别计算；
- **不可用时**：`spectrum()` 抛 `ReferenceUnavailable`（自定义异常），runner 捕获后跳过该基准并在报告中标注"tmm 库未安装"。

**3.2 OpenFilters 静态数据（openfilters.py）**
- 数据存放：`app/verification/reference_data/`，命名 `<case_id>__<config_hash>__{R,T,A}.csv`（config_hash 由 CaseConfig 计算，保证配置变更后不误用旧数据）；
- CSV 格式约定：表头 `wavelength_nm,R,T,A`，无注释行；
- `load(case) -> SpectrumResult`：读取三个文件并校验：
  - 波长网格与网页网格一致（容差 1e-6 nm）——不一致时以网页网格为基准线性插值并记录"重采样"标记；
  - 数据点落在材料光学数据覆盖范围内（超出部分不计入逐点比对，test.md §3.2）；
  - 缺失文件 → 抛 `ReferenceUnavailable`，报告中标注"缺少 OpenFilters 基准数据"。

**独立性**：仅依赖 numpy 与 common.py；tmm 库为可选依赖。
**测试要点**：
- `available()` 在未安装时返回 False（测试用 monkeypatch 模拟）；
- `ReferenceUnavailable` 携带可读中文原因；
- CSV 解析：正常文件 / 缺列 / 波长不一致 / 空文件各构造用例；
- 单层透明膜：tmm_lib 结果与 V2 解析解一致（<1e-6，验证封装正确性）。

---

### V4 对比统计模块（compare.py）

**职责**：逐点比对网页与基准光谱，计算偏差与达标率，给出 PASS/FAIL 判定（test.md §4 工程精度标准）。

**内部设计**（纯函数，输入输出见 §4）：
- `relative_error(web, ref) = |web − ref| / max(|ref|, 1e-6)`（避免除零，test.md §4）；
- `compare(input: ComparisonInput) -> ComparisonSummary`：
  1. 校验两光谱波长网格一致，不一致抛 `ValueError`；
  2. 逐点计算 T/R/A 相对误差与能量偏差 |R+T+A−1|；
  3. 统计达标率：相对误差 < 1e-3 计达标；**判定规则**：达标占比 ≥ 95% 且最大值 < 5e-3，能量最大偏差 < 0.5%；
  4. 生成 `failures`：列出超标波长点（最多前 10 个）与对应偏差；
- 综合 `pass_`：三项指标全部满足；
- 辅助函数：`band_stats(...)` 供长波/PAR/热性能标量指标比对（对 ε、T_PAR 等标量直接比相对误差 < 1e-3）。

**独立性**：纯函数，无 I/O。
**测试要点**（构造已知偏差数据）：
- 网页=基准 → 全达标、pass_=True；
- 单点构造 2e-3 相对误差 → 达标率 <100% 但 ≥95% 且最大 <5e-3 → 仍 pass；
- 构造 6e-3 最大偏差 → pass_=False 且 failures 含该点；
- 能量偏差构造 0.6% → 判 FAIL；
- 波长网格不一致 → 抛 ValueError。

---

### V5 报告生成模块（charts.py、report/）

**职责**：生成对比图与独立 PDF 验证报告（test.md §7 结构）。

**内部设计**：
- `charts.py`：
  - `overlay_spectrum(case, web, reference, path)`：T/R/A 三子图，网页与基准叠画（网页实线、基准虚线，同色系），复用现有图表样式（`app/charts/style.py`），保存 PNG；
  - `deviation_curve(input, deviations, path)`：相对误差曲线（对数纵轴），标注超标点；
  - 每算例每基准产出 2 张图。
- `report/template.py`：独立 HTML 模板 `validation_report.html`，章节对应 test.md §7 的 8 个章节；图表以 base64 内嵌；样式仿照业务报告但独立维护，不复用 `html_template.py`；
- `report/renderer.py`：
  - `render_pdf(context: ReportContext) -> bytes`：调用 `config.register_platform_libraries()` 后 WeasyPrint 渲染（与业务 pdf_engine 同依赖，但独立模板与数据流）；
  - 输出路径：`data/verification_reports/verification_YYYYMMDD_HHMMSS.pdf`；
  - 失败回退：同业务约定，捕获后以 SimSun 单一字体栈重渲染一次。

**报告内容（对应 test.md §7）**：
| 章节 | 数据来源 |
|------|----------|
| 1 概述 | runner 传入版本/日期/基准工具版本 |
| 2 配置快照 | CaseConfig + 各算例结构 |
| 3 轨 A 解析对比 | V2 结果 + V4 summary |
| 4 轨 B 软件对比 | V3 结果 + V4 summary + 叠图/偏差图 |
| 5 衍生指标验证 | 长波 ε、PAR、热性能比对表 |
| 6 降级链验证 | C7 及实际触发事件的算法与原因（来自 calculate() 的 degraded） |
| 7 结论 | 总体 PASS/FAIL + failures 汇总 |
| 8 附录 | 参考数据来源、算例输入、复现步骤 |

**独立性**：依赖 V4 输出结构与 matplotlib/weasyprint，不依赖 V1~V3 内部。
**测试要点**：
- 用固定样例数据生成 PDF，断言文件非空且以 `%PDF` 开头；
- 模板渲染含所有 8 章节标题；
- 缺基准（ReferenceUnavailable）时报告生成不抛错，章节标注跳过原因。

---

### V0 编排器（cli.py、runner.py）

**职责**：串联 V1~V5，提供 CLI 入口。

**CLI 子命令**（argparse）：
```
python -m app.verification.cli run                 # 执行完整验证并输出 PDF
python -m app.verification.cli run --cases C1,C3   # 只跑指定算例
python -m app.verification.cli run --db-only       # 只跑数据库组合算例
python -m app.verification.cli list-cases          # 打印可用算例清单
python -m app.verification.cli export-reference    # 为轨 B 算例导出 OpenFilters 输入模板
```

**runner 主流程**（`run(case_ids | None) -> VerificationOutput`）：
```
1. 初始化数据库会话（复用 app.database）
2. V1 加载算例（内置 + 数据库组合）
3. 对每个算例：
   a. 配置快照 → 调用 calculation_service.calculate() 取网页结果（复用线上管线，解析其 optical 光谱与 degraded）
   b. 若算例含轨 A → V2 解析光谱
   c. 若算例含轨 B → V3 tmm_lib / openfilters 基准光谱（任一不可用则记录跳过）
   d. V4 对每个可用基准做对比统计
   e. 收集长波 ε / PAR / 热性能标量与基准比对（基准取自 V2/V3 同条件重算或预置值）
4. V5 生成图表与 PDF 报告
5. 输出：报告文件路径 + 汇总 PASS/FAIL（CLI 退出码 0=全部通过 / 1=存在 FAIL）
```

**数据库算例的 n/k 获取**：在 runner 中对每个算例用 `interpolate_nk` 在算例网格上预插值为离散光谱，再构造 n_list 传入计算管线，与线上行为一致；同时为 V3 基准提供同网格数据。

**独立性**：唯一依赖全部模块的层；仅做端到端冒烟测试（构造最小算例跑通全链路）。

---

## 6. 数据流与产物

```
算例定义(V1) ──► 网页计算(calculate) ──┐
                ├─► 解析基准(V2) ──────┤
                ├─► tmm库(V3) ─────────┼──► 对比统计(V4) ──► 图表(V5) ──► PDF报告
                └─► OpenFilters(V3) ───┘        │
                                               └─► 判定 PASS/FAIL（CLI 退出码）
```

| 产物 | 位置 | 说明 |
|------|------|------|
| OpenFilters 静态基准 | `app/verification/reference_data/*.csv` | 随仓库存档，可复现 |
| 验证报告 PDF | `data/verification_reports/*.pdf` | 运行时生成 |
| 中间图表 | 报告内嵌 base64 | 不落盘（或临时目录） |

---

## 7. 依赖管理与运行环境

- **新增依赖**：`tmm`（Byrnes, 2016）为**可选**，仅验证环境安装；写入独立文件 `backend/requirements-verification.txt`，不并入 `requirements.txt`；
- 运行验证前检查：`python -c "import tmm"` 失败时仅影响轨 B 的 tmm_lib 基准（报告中标注"未安装"），不影响其余验证；
- OpenFilters 本身是 Windows 桌面软件，不随项目安装；其输出数据由用户导出后放入 `reference_data/`（`export-reference` 子命令生成可参考的输入模板）；
- 代码质量：新增代码通过 ruff（沿用 pyproject.toml 配置）、mypy strict、pytest（`tests/test_verification/`）。

---

## 8. 测试策略汇总

| 层 | 测试文件 | 覆盖要点 |
|----|----------|----------|
| V1 | test_cases.py | 算例完整性、数据库算例组合、缺失材料跳过 |
| V2 | test_analytic.py | Fresnel 手算值、λ/4 一致性、无吸收 A≡0、斜入射 |
| V3 | test_tmm_lib.py / test_openfilters.py | 封装正确性（对 V2 解）、可选依赖探测、CSV 异常 |
| V4 | test_compare.py | 已知偏差数据下的统计与判定逻辑 |
| V5 | test_report.py | PDF 生成、模板章节、缺基准不崩 |
| 端到端 | test_runner.py | 最小算例全链路冒烟、退出码 |

---

## 9. 验收对照（test.md §4 → 实现落点）

| test.md 验收项 | 实现模块 |
|----------------|----------|
| T/R/A 相对误差 < 1e-3，达标率 ≥95% | V4 compare() |
| 能量守恒 \|R+T+A−1\| < 0.5% | V4（能量偏差统计） |
| 长波 ε / PAR / 热性能相对误差 < 1e-3 | V4 band_stats() |
| 降级链触发记录完整、结果物理合理 | runner 读取 calculate() 的 degraded + V4 合理性检查 |
| 报告包含配置快照、对比图表、PASS/FAIL | V5 |

---

## 10. 待评审问题（评审时需确认）

1. 内置算例 C4~C6 的厚度取值（PE 100μm、PE80+EVA60μm）为设计建议值，是否需要按实际棚膜规格调整？
2. OpenFilters 基准数据由你导出后存放 `reference_data/`——是否需要我提供其导出的**精确操作步骤**文档，还是由你按 CSV 格式约定自行导出？
3. CLI 是否需要支持"验证报告留档自动命名/覆盖"策略（按日期保留 N 份）？
