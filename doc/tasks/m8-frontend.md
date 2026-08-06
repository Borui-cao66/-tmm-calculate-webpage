# M8 前端界面模块 — 任务清单

> 对应设计：detailed-design.md §5 M8
> 依赖：M1~M7 的 REST API 契约
> 前置：各模块 API 定型后可分 Tab 并行联调

## 任务清单

- [x] T8.1 页面骨架
  - `index.html`：顶部 Logo（唯一视觉焦点）+ Tab 导航（材料库/计算/图表/历史对比/作物匹配/AI 分析/报告/设置）+ 内容区
  - 验收：骨架完整，Tab 可切换，Logo 仅顶部一次 ✅

- [x] T8.2 全局样式
  - `css/style.css`：impeccable 设计规范——清新明亮配色、无渐变、合理的间距/行高/边距、WCAG 对比度
  - 响应式（桌面优先，窄屏可读）
  - 验收：视觉符合规范；对比度满足可访问性 ✅

- [x] T8.3 前端基础设施
  - `js/api.js`：统一 fetch 封装（错误 toast、loading 状态、JSON 解析）
  - `js/ui.js`：Tab 切换、表单校验、toast 提示
  - 验收：API 错误显示后端中文 message；loading 正常 ✅

- [x] T8.4 Tab1 材料库页面
  - 列表/检索、新增/编辑表单（含光学数据录入：手动逐点 + 批量粘贴）、CSV 导入 + 模板下载、删除（含内置/被引用保护提示）
  - 验收：全流程可用，错误提示符合后端行为 ✅

- [x] T8.5 Tab2 计算页面
  - 层列表动态增删/排序；每层选材料→读详情→填厚度（μm 默认，可切 mm/nm）
  - 计算按钮→POST /api/calculation→结果卡片（热性能表 + 光学汇总 + 降级标注）+ 图表区
  - 入射角/波长等高级参数可展开配置
  - 验收：≤10 层增删排序正常；结果展示完整；降级时显示"使用 XX 算法"提示 ✅

- [x] T8.6 Tab3 图表页面
  - 选择图表类型→生成→SVG 预览 + PNG 下载
  - 中英切换影响图表标注
  - 验收：4 类图表均可预览与下载 ✅

- [x] T8.7 Tab4 历史记录与对比
  - 记录列表（重命名/删除/查看详情）；"保存当前计算"入口
  - 勾选两条→两两对比表（含差异列）+ 对比图；多选→汇总矩阵表 + 排序 + 汇总图
  - 验收：两种对比方式均可用 ✅

- [x] T8.8 Tab5 作物匹配
  - 作物库管理（CRUD，含需求谱录入）
  - 对当前计算执行匹配→评分列表 + 匹配图
  - 验收：匹配全流程可用；兜底标注（"数据不足"等）正确显示 ✅

- [x] T8.9 Tab6 AI 分析
  - 一键分析按钮→展示 Markdown 结论；追问输入框→对话记录展示
  - 失败提示（无密钥/无效/限流/网络）分类显示
  - 验收：分析/追问可用；错误提示清晰 ✅

- [x] T8.10 Tab7 报告导出
  - 选择来源（当前计算/历史案例）、语言（中文/英文）、格式（PDF/Word）→ 生成 → 下载
  - 验收：4 种组合（2 格式×2 语言）均可下载 ✅

- [x] T8.11 设置区
  - API 密钥（掩码显示 + 保存）、默认计算参数（入射角/采样点/长波段/黑体温度/匹配权重）
  - 验收：保存后重新打开仍生效 ✅

- [x] T8.12 浏览器手动测试
  - 按 detailed-design §9 前端清单执行：7 Tab 主流程 + 错误提示 + 中英切换 + 下载
  - 验收：全流程走通无阻断 ✅

- [x] T8.13 光谱图交互式数据提示（增强）
  - 光谱曲线图改为前端 Canvas 交互重绘（`js/chart_interactive.js`），两处（性能计算页结果区 + 科研图表页预览）生效
  - 悬停绘图区实时显示 "λ: 550 nm | T: 0.63 | R: 0.04 | A: 0.34"（波长置前取整 nm + T/R/A 两位小数），半透明白浮层跟随鼠标、边缘自动翻转不越界、移出图表区域消失
  - 左侧 Y 轴比例分度 0/0.2/0.4/0.6/0.8/1（前端 Canvas 显式字面量刻度 + 后端 matplotlib `set_yticks`）；横轴自适应 ±5% 边距 + 6~8 个刻度
  - 右上角图例"配色横线 + 文字"标注 T/R/A（蓝=透过率、橙=反射率、绿=吸收率）：前端加粗加长（2.5px×20px）白底圆角框；后端 `frameon=True` 白底框 + 指标框；PAR/长波色块一并入图例
  - 下载仍由后端 matplotlib 生成 SVG/PNG
  - 修复 yTicks 作用域 bug：刻度数组从 `drawPlot` 内部提升到 `create` 作用域（此前 `drawAxes` 引用致 ReferenceError，Y 轴刻度与图例整体未绘制——即"左侧缺分度"表象根因）
  - 下载图与显示图一致性修复：后端 matplotlib 图样式对齐前端 Canvas（Y 轴刻度标签 `set_yticklabels(["0","0.2",...])` 0/1 不带小数、图例 `fancybox=True` 圆角白底框、指标框上移至图例正下方）；图表静态服务 `NoCacheStaticFiles` 强制 `Cache-Control: no-cache, no-store, must-revalidate`；前端图表 URL 统一加 `?t=Date.now()` 时间戳绕浏览器磁盘缓存
  - 验收：Playwright 浏览器端到端验证通过（悬停 λ+T/R/A、Y 轴 6 档刻度、图例三色横线、两处页面、PNG 下载、控制台 0 错误） ✅

## 完成定义
- [x] 全部任务勾选完成
- [x] 浏览器手动测试清单通过（end-to-end 主链路：材料→计算→图表→保存→对比→匹配→AI→报告）

## 实现说明（M8 收尾）

- **文件**：`backend/app/static/` 下 `index.html`、`css/style.css`、`js/api.js`、`js/ui.js` 及 8 个 Tab 模块（materials/calculation/charts/records/crops/ai/report/settings）。
- **设置区后端**：`config_api.py` 新增 GET/PUT `/api/config/defaults`（合并 app_config 与代码默认值，PUT 仅覆盖提供字段）与 GET/PUT `/api/config/match_weights`（光谱+环境=1 校验）；`schemas.py` 新增 `CalcDefaultsIn/Out`、`MatchWeightsIn`（含权重和=1 校验）。
- **启动自初始化**：`main.py` 增加 lifespan——启动时建表并幂等导入内置材料/作物种子数据（此前缺失导致前端材料/作物列表为空）。
- **E2E 修复的缺陷**：
  1. `delete_record` 现在先清理 `record_layers` 再删记录，避免残留层引用导致材料误报"被历史案例引用"（T8.12 回归测试覆盖）；
  2. 两两对比中近零基数（比例指标 <0.001）不再计算差异百分比，返回 null 由前端显示"—"（避免天文数字）。
- **质量门禁**：pytest 293 passed / 覆盖率 96% / ruff 0 / mypy 0。
