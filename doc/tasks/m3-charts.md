# M3 科研图表生成模块 — 任务清单

> 对应设计：detailed-design.md §5 M3 / F3
> 依赖：M2（计算结果数据结构）
> 前置：M2 的数据结构定型后可并行开发

## 任务清单

- [x] T3.1 图表统一样式模块
  - matplotlib 样式封装：坐标轴粗细、字号（轴 10.5pt/标题 12pt）、nature 风格配色板、细网格、图例规范
  - PAR 区段浅色高亮、长波区段另一浅色高亮
  - 验收：所有图表调用统一样式函数，输出风格一致
  - ✅ 完成：app/charts/style.py（Paul Tol 色盲友好色板 + highlight_bands）+ 5 个测试（2026-08-06）

- [x] T3.2 光谱曲线图
  - x=波长（nm，线性/对数可切），y=T/R/A 三曲线
  - 高亮 PAR 与长波段；标注 PAR 均值、长波发射率
  - 验收：生成 PNG(300dpi)+SVG，图例/高亮/标注存在
  - ✅ 完成：render_spectrum_chart + 5 个测试（三曲线/高亮/标注/PNG/SVG/中英）（2026-08-06）

- [x] T3.3 性能对比图
  - ≥2 方案关键指标分组柱状图（导热、发射率、PAR 透过率等），自动并列小图
  - 验收：2 个与 5 个方案均正确渲染
  - ✅ 完成：render_comparison_chart（自动 3 列小图 + 柱顶数值标注）+ 5 个测试（2026-08-06）

- [x] T3.4 作物匹配图
  - 雷达图（各作物分项：光谱/温度/湿度）或横向条形图（综合排名），按数据自动选择
  - 验收：≥2 作物渲染正常；单作物也能渲染
  - ✅ 完成：render_match_chart（≥2 作物雷达 / 单作物横向条形）+ 5 个测试（2026-08-06）

- [x] T3.5 结构示意图
  - 多层横截面：不同材料不同填充色 + 材料名与厚度标注
  - 验收：3 层用例标注正确，图层顺序与输入一致
  - ✅ 完成：render_structure_chart（归一化宽度矩形 + 色板配色 + 材料名/厚度标注）+ 6 个测试（2026-08-06）

- [x] T3.6 图表 i18n 与字体
  - zh/en 文案表（标题、轴标签、图例）；图表字体按 M7 字体规则（中文字体缺失回退宋体）
  - 验收：zh/en 两种请求输出对应语言标注；无缺字警告
  - ✅ 完成：app/charts/i18n.py（STRINGS 双语文案表 + tr()）+ app/charts/fonts.py（中文字体链，SimSun 兜底）+ 8 个测试（含无缺字警告断言）（2026-08-06）

- [x] T3.7 图表文件管理
  - 输出至 `data/charts/`，命名 `chart_{type}_{uuid}.png|.svg`
  - 响应返回 `{files: [{type, format, url}]}`
  - 验收：文件落盘、URL 可访问、重复生成不冲突
  - ✅ 完成：app/charts/storage.py（save_chart 返回 ChartFileOut 清单）+ 静态挂载 /api/charts/files + 5 个测试（含 URL 可访问）（2026-08-06）

- [x] T3.8 图表 API
  - POST `/api/charts/spectrum|comparison|match|structure`（body 携带计算数据或 record_id）
  - 验收：4 个接口均可生成；`tests/test_api/test_charts.py` 通过
  - ✅ 完成：app/api/charts.py（4 端点 + _render_and_save 统一错误处理）+ 7 个测试（含 422 非法输入）（2026-08-06）

## 完成定义
- 全部任务勾选完成
- 4 类图表均可通过 API 生成 PNG/SVG，中英两版正常
