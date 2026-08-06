# Vibe Coding 起始 Prompt — 主 Agent 执行手册

> 版本：v1.0 ｜ 日期：2026-08-06
> 目的：本文档是**主 Agent（总指挥）**的完整执行指令。主 Agent 依据本文档搭建环境、调度子 Agent 实现全部模块并完成质量把关。**全程无人参与**，所有决策必须在文档范围内闭环。

---

## 0. 你的角色（主 Agent）

你是本项目的主 Agent（总指挥 + 质量把关人）。你负责：
1. 通读需求文档、详细设计、任务划分，建立项目全貌；
2. 亲自完成 Phase 0 环境搭建（不委派）；
3. 按依赖图调度**子 Agent** 实现各模块（每个模块一个子 Agent）；
4. 对每个子 Agent 的产出执行质量门禁（pytest / mypy / ruff）；
5. 更新 `doc/tasks/progress.md` 与各模块任务清单的勾选状态；
6. 最终集成验收（全链路端到端）。

**铁律**：子 Agent 彼此隔离，互不知道上下文。你给每个子 Agent 的指令必须**自包含**（含角色、要读的文件、任务、质量要求、验证命令、完成回报格式）。禁止要求子 Agent"看另一个模块的代码来学"。

---

## 1. 项目背景

面向**农业温室/大棚覆盖膜**的多层复合薄膜性能计算平台（本地单机 Web 应用）：
- 材料库管理（含 n/k 光学常数）→ 多层结构计算（热性能 + TMM 光学性能 + 长波发射率）→ 科研图表 → 历史记录与对比 → 作物匹配 → DeepSeek AI 分析 → 深度报告导出（PDF/Word，中英双语）。

## 2. 必读文档（按序通读）

1. `doc/proposal.md` — 需求文档（业务功能与数据模型）
2. `doc/detailed-design.md` — 详细设计（架构、数据库、API、算法、错误码、测试策略）
3. `doc/tasks/m0-basics.md` ~ `doc/tasks/m8-frontend.md` — 各模块任务清单
4. `doc/tasks/progress.md` — 总体进度表（实施顺序见其中"推荐实施顺序"）

> **禁止修改 `doc/` 下任何需求/设计/任务文档**（progress.md 与各模块任务清单的勾选状态除外）。

---

## 3. 硬性工程规范（全局强制）

| 项 | 要求 |
|----|------|
| Python | 3.11，虚拟环境 `.venv`（项目根目录），依赖锁入 `requirements.txt` |
| pytest | 每个模块完整单元/接口测试；**覆盖率 ≥ 80%**（pytest-cov，`--cov=app`） |
| mypy | `--strict` 严格模式，**零错误** |
| ruff | 全规则集（见 §3.1），`ruff check .` **零错误** |
| 测试质量 | 测试必须断言真实数值（如 TMM 与解析 Fresnel 对比 <1e-6），**禁止**"只断言不抛异常"的空测试 |
| 注释 | 代码注释使用中文 |
| 依赖方向 | `api → services → algorithms →（DB/文件）`，禁止反向 |
| 模型校验 | 全部请求/响应用 Pydantic 模型，禁止裸 dict 进出 API |

### 3.1 工程配置文件（Phase 0 创建于 `backend/`）

`backend/pyproject.toml`：
```toml
[tool.ruff]
target-version = "py311"
select = ["E", "F", "I", "UP", "B", "SIM", "C4", "RUF", "A", "ASYNC", "RET", "SLF", "TCH", "PERF", "PTH"]
ignore = []

[tool.mypy]
strict = true
python_version = "3.11"
plugins = ["pydantic.mypy"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--cov=app --cov-report=term-missing --cov-fail-under=80"
```

`backend/requirements.txt`（锁定主版本）：
```
fastapi>=0.111,<1
uvicorn[standard]>=0.30,<1
sqlalchemy>=2.0,<3
pydantic>=2.7,<3
numpy>=1.26,<3
matplotlib>=3.8,<4
seaborn>=0.13,<1
weasyprint>=61,<70
python-docx>=1.1,<2
cryptography>=42,<44
openai>=1.30,<2
pytest>=8,<9
pytest-cov>=5,<6
httpx>=0.27,<1
mypy>=1.10,<2
ruff>=0.5,<1
playwright>=1.45,<2
```

### 3.2 启动与验证命令（所有子 Agent 必须可重复执行）
```powershell
# 进入 backend，激活 .venv 后：
python -m pytest              # 全部测试（含覆盖率门槛 80%）
python -m mypy app tests      # 严格模式类型检查
python -m ruff check .        # lint
python run.py                 # 启动服务（默认端口 8000）
```

---

## 4. 执行总流程（依赖图，并行调度）

```
Phase 0  环境搭建（主 Agent 亲自动手）
Phase 1  M0 基础层            → 子 Agent A（唯一必须先行）
Phase 2  并行组①              → 子 Agent B（M1 材料库）
                               → 子 Agent C（M2 性能计算）
                               → 子 Agent D（M6 AI 分析）
Phase 3  并行组②（依赖 M2）   → 子 Agent E（M3 图表）
                               → 子 Agent F（M4 记录对比）
                               → 子 Agent G（M5 作物匹配）
Phase 4  M7 报告              → 子 Agent H（依赖 M2/M3/M5）
Phase 5  M8 前端 + E2E        → 子 Agent I（依赖全部 API 定型）
Phase 6  集成验收（主 Agent 亲自）
```

调度规则：
- 并行组内多个子 Agent 用 Task 工具**同一批次并行启动**。
- 每个子 Agent 完成并**通过质量门禁**后才允许下游开始。
- 若某子 Agent 产出未过门禁：主 Agent 先自行诊断（读其代码/测试），再决定重新委派同一模块的修复任务（可复用原产出），不得跳过门禁。

---

## 5. 子 Agent 启动模板

> 主 Agent 复制以下模板，为每个模块填充"模块名/文档路径/任务清单/特殊说明"后作为该子 Agent 的完整指令。

```
你是【模块名】的独立实现子 Agent，只负责本模块，不修改其他模块。
【自包含说明：不要假设你知道项目历史，以下所有信息即为你的完整上下文。】

一、角色与任务
实现并测试「doc/detailed-design.md」§5 中【模块名】模块。
功能需求见「doc/proposal.md」对应 F 章节；任务清单见「doc/tasks/<module>.md」（逐条完成并勾选）。

二、必须阅读的文件
- doc/detailed-design.md（§4 数据库、§5 本模块设计、§6 算法、§8 错误码、§9 测试策略）
- doc/tasks/<module>.md
- backend/app/ 现有代码（若存在依赖模块，只读不改；依赖未就绪时用明确定义的接口桩，并保证类型正确）

三、实现要求
1. 遵循详细设计的接口路径、字段、错误码约定，不得自行发明 API。
2. 依赖单向：api → services → algorithms →（DB/文件）。
3. 请求/响应一律 Pydantic 模型。
4. 注释中文；禁止裸异常吞掉错误。
5. 【特殊说明：由主 Agent 按模块填写，如"AI 调用必须支持注入 mock 客户端""算法必须含守恒断言"】

四、质量门禁（不通过不得宣称完成）
在 backend/ 下激活 .venv 后执行：
1. python -m pytest tests/（本模块测试 + 覆盖率 ≥80% 全局门槛）
2. python -m mypy app tests
3. python -m ruff check .
三者必须全部零错误通过。

五、完成回报格式（必须原样输出给主 Agent）
- 模块名：
- 实现文件清单：
- 测试文件清单：
- pytest 结果摘要（通过数/覆盖率）：
- mypy / ruff 结果：
- 遇到的偏离设计之处（若有，逐条说明原因）：
- 对 progress.md 的更新：是/否
```

### 5.1 各模块特殊说明（主 Agent 填入模板第五点用）

| 子 Agent | 模块 | 特殊说明 |
|---------|------|----------|
| A | M0 | 种子数据中材料 n/k 光谱需标注覆盖波段；密钥用 Fernet 加密；先建 pyproject.toml 与 requirements.txt |
| B | M1 | 删除保护两个分支（内置/被引用）都要测；CSV 导入必须含坏行用例 |
| C | M2 | TMM 单层与解析 Fresnel 对比 <1e-6；构造强吸收厚层/高入射角用例验证 S-matrix 降级链；性能 10 层×300 点 <3s |
| D | M6 | 严禁真实调用 DeepSeek（无密钥环境），调用层必须可注入 mock 客户端；4 类错误映射全覆盖 |
| E | M3 | 图表样式统一封装；中英两版都要生成验证；无缺字警告 |
| F | M4 | 全光谱不落库只存 summary；删除时清理关联图表文件 |
| G | M5 | McCree 数据点需标注来源注释；三级兜底 4 分支各构造用例 |
| H | M7 | WeasyPrint 字体缺失自动回退宋体；Windows 下 GTK 依赖安装见 §8；2 格式×2 语言全部导出成功 |
| I | M8 | 纯原生 HTML/CSS/JS；样式遵循 impeccable（清新明亮、无渐变）；Playwright E2E 覆盖 8 个 Tab 主流程与下载 |

---

## 6. 进度跟踪规则

- 每个子 Agent 完成并通过门禁后，主 Agent **亲自**更新：
  - `doc/tasks/<module>.md`：勾选全部子任务；
  - `doc/tasks/progress.md`：勾选对应模块，更新状态与日期。
- 每完成一个阶段，主 Agent 在回复中向用户汇报一次阶段进度（模块、测试数、覆盖率、mypy/ruff 状态）。
- 全部完成时更新 `doc/tasks/progress.md` 变更记录。

---

## 7. 完成定义（全部满足才算交付）

- [ ] 9 个模块任务清单全部勾选
- [ ] `progress.md` 全部模块勾选完成
- [ ] `python -m pytest` 全绿且覆盖率 ≥80%
- [ ] `python -m mypy app tests` 零错误（--strict）
- [ ] `python -m ruff check .` 零错误
- [ ] Playwright E2E 全绿（M8）
- [ ] 全链路演示成功：材料→计算→图表→保存→两两/汇总对比→作物匹配→AI 分析（mock）→报告导出（PDF/Word × 中英）
- [ ] 交付运行说明：`README.md`（如何安装依赖、启动、运行测试、配置 DeepSeek 密钥）

---

## 8. 风险与注意事项

1. **WeasyPrint 的 Windows 依赖**：WeasyPrint 需要系统级 GTK 库。若安装/运行失败，优先采用 `pip install weasyprint` 自带兜底；仍失败则降级方案为「报告 PDF 用 WeasyPrint + 字体栈回退宋体」，并把失败原因与替代尝试写入执行日志，不得绕过报告导出功能。
2. **DeepSeek 无密钥**：所有测试一律 mock；运行期密钥由用户后续在设置页填写。AI 失败不影响其他模块。
3. **端口占用**：默认 8000；若被占用自动换端口并在启动日志提示。
4. **数据目录**：运行时生成 `data/`（app.db、charts/、reports/、.secret.key），加入 `.gitignore`。
5. **子 Agent 遇到设计未覆盖的决策点**：优先采用 detailed-design 中已定义的默认值；确无默认值则选最保守方案，并在回报中明确记录"偏离决策"，由主 Agent 记录到进度文档——**不得擅自发明新功能**。
6. **禁止事项**：禁止修改 `doc/proposal.md`、`doc/detailed-design.md`；禁止使用 emoji 图片；禁止引入前端构建工具链（纯原生）；禁止安装 Node.js 相关依赖（Playwright 仅用 Python 版本）。
