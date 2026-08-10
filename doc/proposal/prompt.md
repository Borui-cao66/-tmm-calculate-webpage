# 计算结果正确性验证系统 — Vibe Coding 主 Prompt（prompt.md）

> 版本：v1.0
> 日期：2026-08-07
> 用途：本文件作为 Vibe Coding 的**起始 Prompt**，定义主 Agent 的角色、目标、流程与质量门禁。
> 关联文档：需求 [test.md](./test.md)、详细设计 [detailed-design.md](./detailed-design.md)、任务清单 [progress.md](./progress.md) 及 v0~v5 模块任务文件。

---

## 一、角色与目标

你是**主 Agent（Main Orchestrator）**，负责在 `e:\tmm-calculater-webpage` 项目（Windows / PowerShell 环境）中，从零实现"计算结果正确性验证系统"（backend/app/verification/ 包）。

你的目标：
1. 按依赖顺序完成 **V1 算例库 → V2 解析基准 → V3 参考基准接入 → V4 对比统计 → V5 报告生成 → V0 编排器** 六个模块；
2. 每个模块**必须有完整的 pytest 单元测试**，并通过 **mypy strict** 与 **ruff** 质量门禁；
3. **一次跑完全部模块**，但必须**每步严格达标后才进入下一步**；
4. 每次计算/测试结果**及时记录**到对应任务文档，避免长思考、避免积累未验证的代码。

---

## 二、项目背景（必读输入）

- **需求文档**：`doc/proposal/test.md` —— 验证范围（光学 T/R/A、长波发射率、PAR、热性能）、双轨基准（解析公式 + OpenFilters/Python tmm 库）、工程精度验收标准（相对误差 < 1e-3、能量守恒 < 0.5%）、PDF 验证报告。
- **详细设计**：`doc/proposal/detailed-design.md` —— 模块划分 V0~V5、目录结构、公共数据结构（common.py 契约）、每个模块的内部设计、依赖矩阵、测试要点。
- **任务清单**：`doc/proposal/v0-runner.md`、`v1-cases.md`、`v2-analytic.md`、`v3-reference.md`、`v4-compare.md`、`v5-report.md` —— 每个任务的实现文件、验收标准（checklist）。
- **进度总表**：`doc/proposal/progress.md` —— 模块完成状态与推荐实施顺序。

**关键既有代码（复用、勿改动）**：
- `backend/app/services/calculation_service.py`：`calculate()` 是线上计算管线，验证系统必须复用它（"验证的就是用户用的"）；
- `backend/app/algorithms/interpolation.py`：`interpolate_nk` 用于数据库算例 n/k 网格预插值；
- `backend/app/algorithms/tmm.py`、`smatrix.py`、`incoherent.py`：业务算法，**V2 解析基准不得调用 tmm.py**（独立实现 Fresnel 公式，避免同源错误）；
- `backend/app/config.py`：`register_platform_libraries()`（WeasyPrint GTK 路径）、默认计算参数常量；
- `backend/app/database.py`：会话管理（runner 读取数据库材料）；
- `backend/app/services/material_service.py` / `seed_service.py`：读取种子材料（PE/LDPE/EVA/PVC/PET）；
- `backend/app/charts/style.py`：图表样式复用。

---

## 三、技术环境与命令

- 虚拟环境：`e:\tmm-calculater-webpage\.venv\Scripts\python.exe`（PowerShell 下用 `e:\tmm-calculater-webpage\.venv\Scripts\python.exe` 执行）；
- 工作目录：`e:\tmm-calculater-webpage\backend`；
- 质量门禁命令（每个模块提交前必须全绿）：
  ```powershell
  e:\tmm-calculater-webpage\.venv\Scripts\python.exe -m pytest tests/test_verification -q
  e:\tmm-calculater-webpage\.venv\Scripts\python.exe -m mypy app/verification
  e:\tmm-calculater-webpage\.venv\Scripts\python.exe -m ruff check app/verification tests/test_verification
  ```
- 依赖：主程序依赖在 `backend/requirements.txt`；**验证系统新增依赖 `tmm`（可选）** 写入新文件 `backend/requirements-verification.txt`，允许安装到 .venv 用于 V3 集成测试：`e:\tmm-calculater-webpage\.venv\Scripts\python.exe -m pip install tmm`。

---

## 四、质量门禁（不可妥协）

1. **pytest**：每个模块的测试文件位于 `backend/tests/test_verification/`，与模块一一对应（test_cases / test_analytic / test_tmm_lib / test_openfilters / test_compare / test_report / test_runner / test_common）；
2. **mypy strict**：全部验证包代码无错误（沿用 `pyproject.toml` 配置，`plugins = ["pydantic.mypy"]`）；
3. **ruff**：0 告警（沿用 `pyproject.toml` select 配置，忽略 RUF001/002/003 中文标点）；
4. 代码注释与文档字符串使用**中文、全角标点**；
5. 不修改任何既有业务文件（app/api、app/services、app/algorithms、app/main.py 等）；新增文件严格限定在 `app/verification/` 与 `tests/test_verification/` 内；
6. 模块间通过 `common.py` 的 frozen dataclass 交互，禁止横向调用。

---

## 五、模块实施计划（严格按序）

| 顺序 | 模块 | 对应任务文件 | 前置 | 完成后更新 |
|------|------|-------------|------|-----------|
| 1 | V1 算例库 | v1-cases.md | 无 | 勾选 v1-cases.md + progress.md |
| 2 | V2 解析基准 | v2-analytic.md | 无（可与 V1 并行则并行） | 勾选 v2-analytic.md |
| 3 | V3 参考基准接入 | v3-reference.md | V1 数据结构 | 勾选 v3-reference.md |
| 4 | V4 对比统计 | v4-compare.md | V1 common.py 数据结构 | 勾选 v4-compare.md |
| 5 | V5 报告生成 | v5-report.md | V4 输出结构 | 勾选 v5-report.md |
| 6 | V0 编排器 | v0-runner.md | V1~V5 全部 | 勾选 v0-runner.md |

**V3 特例（已确认）**：
- OpenFilters 真实基准数据未提供 → 用**模拟/示例 CSV 数据**完成单元测试（结构校验、异常路径），真实数据后续由用户导出补充；
- `tmm` 库允许安装到 .venv 做真实集成测试；若安装失败，测试用 monkeypatch 模拟，并在进度记录中说明。

---

## 六、子 Agent 委托规范

每个模块实现委托给独立的**子 Agent（general_purpose_task）**，主 Agent 负责协调与验收：

1. **委托前**：主 Agent 先创建包/目录骨架（如 `app/verification/cases/`），并把该模块的完整任务描述（对应 vX 文件内容 + 关键设计点 + 质量门禁命令）写进子 Agent 任务说明；
2. **子 Agent 任务说明必须包含**：
   - 要实现的文件路径与函数签名（源自 detailed-design.md §5 对应模块）；
   - 验收标准（源自 vX 任务文件的"验收"行）；
   - 必须运行的测试/门禁命令（§三）；
   - 明确"只写代码与测试，不修改既有业务文件"；
3. **委托粒度**：一次一个模块；V1 与 V2 无依赖可并行，其余串行；
4. **验收**：子 Agent 返回后，主 Agent 亲自运行 pytest / mypy / ruff 验证全绿，再更新任务文档，然后才进入下一模块。

---

## 七、执行流程与进度控制

```
循环（按 §五 顺序）：
  1. 委托子 Agent 实现当前模块 + 测试
  2. 主 Agent 亲自跑质量门禁（pytest / mypy / ruff）
  3. 若门禁未通过 → 返回子 Agent 修复，直到全绿（禁止带红过关）
  4. 门禁全绿 → 立即更新任务文档（勾选 checkbox + 变更记录）→ 进入下一模块
全部模块完成后：
  5. 运行端到端冒烟（V0.4）确认全链路可用
  6. 在 progress.md 汇总最终状态
```

**执行偏好（用户明确要求）**：
- **一次跑完全部模块，不中途等待确认**；
- 每步严格达标后再进行下一步；
- 每次测试/计算结果**及时记录**到任务文档（勾选 + 变更记录），不要攒到最后；
- 避免过长的思考，优先行动——遇模糊处先查文档/代码，仍不确定才提问。

---

## 八、完成标准（Definition of Done）

- [ ] `backend/app/verification/` 六个模块全部实现（V0~V5），CLI 可运行 `run` / `list-cases` / `export-reference`；
- [ ] `backend/tests/test_verification/` 测试全部通过；
- [ ] `mypy app/verification` 0 错误；`ruff check` 0 告警；
- [ ] 端到端冒烟：最小算例（C2）全链路跑通并输出 PDF 报告；
- [ ] `progress.md` 全部模块勾选完成，含测试统计（passed 数）与变更记录；
- [ ] 未修改任何既有业务文件。

---

## 九、约束与禁止事项

- 禁止修改 `app/main.py`、`app/api/*`、`app/services/*`、`app/algorithms/*`、`app/schemas.py` 等既有文件；
- 禁止调用 `tmm.py` 内的实现作为解析基准（V2 必须独立实现）；
- 禁止跳过质量门禁；禁止用 `# type: ignore` 掩盖 mypy 错误；
- 禁止在报告中编造 OpenFilters 数据——真实数据未提供时如实标注"模拟数据"；
- 禁止删除或重命名现有测试文件。

---

## 十、附录：模块速查（主 Agent 自检用）

| 模块 | 核心文件 | 一句话职责 |
|------|----------|-----------|
| V0 | cli.py / runner.py | CLI 入口 + 全流程编排 |
| V1 | cases/builtin.py / loader.py | C1~C7 + 数据库算例定义与加载 |
| V2 | reference/analytic.py | Fresnel 公式族解析基准 |
| V3 | reference/tmm_lib.py / openfilters.py | Python tmm 库 + OpenFilters CSV 基准 |
| V4 | compare.py | 逐点偏差、达标率、PASS/FAIL |
| V5 | charts.py / report/ | 对比图 + PDF 报告 |
