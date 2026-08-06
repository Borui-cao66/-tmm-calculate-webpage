# M7 报告生成模块 — 任务清单

> 对应设计：detailed-design.md §5 M7 / F7
> 依赖：M0、M2、M3、M5、M6（输出数据）
> 前置：M2/M3/M5 完成（M6 缺失时 AI 章节可为空）

## 任务清单

- [x] T7.1 报告内容编排
  - 报告模板 7 部分：封面、方案信息、计算结果、科研图表、作物匹配、AI 分析、数据来源与参考文献
  - 输入来源：record_id（或当前计算上下文）
  - 验收：各章节数据字段齐全，缺失章节有占位说明
  - 实现：`app/report/context.py`（ReportContext + build_context，层单位换算 μm、匹配分项、AI 条目、参考文献表、免责声明）

- [x] T7.2 报告 i18n 文案表
  - `i18n/zh.py`、`i18n/en.py`：标题/表头/图注/免责声明等键值文案
  - 用户输入内容（方案名等）原样保留
  - 验收：两套文案键一一对应无遗漏；中英报告内容正确切换
  - 实现：`app/report/i18n.py`（STRINGS zh/en + tr()，键对等测试覆盖）

- [x] T7.3 PDF 引擎（WeasyPrint）
  - HTML 模板 + CSS 分页/表格样式；图表以 base64 内嵌
  - 生成至 `data/reports/`
  - 验收：PDF 可打开，中文正常、分页合理、图片嵌入成功
  - 实现：`app/report/html_template.py`（7 部分 HTML，用户输入全部转义）+ `app/report/pdf_engine.py`（延迟导入，先注册 GTK 搜索路径）

- [x] T7.4 Word 引擎（python-docx）
  - 标题样式、表格、插入图片
  - 验收：docx 可用 python-docx 重新打开，表格与图片存在
  - 实现：`app/report/docx_engine.py`（Normal 样式 + Table Grid + 图片居中）

- [x] T7.5 字体规则与回退
  - CSS 字体栈：中文 `"SimSun","Songti SC",serif`，英文 `"Times New Roman",serif`
  - WeasyPrint 字体缺失自动按字体栈回退；导出抛字体错误时捕获并以宋体（SimSun）重新渲染
  - Word 直接指定 SimSun 字体名
  - 验收：中英 PDF/Word 均正常导出；字体错误时自动回退成功（不报错中断）
  - 实现：`app/report/fonts.py`（font_stack / docx_font）+ pdf_engine 失败重渲染兜底

- [x] T7.6 文件名与下载
  - 命名：`报告_<方案名>_<zh|en>_<YYYYMMDD>.<pdf|docx>`，Windows 非法字符清洗
  - POST `/api/report` 生成 + GET `/api/report/download/{filename}` 下载
  - 验收：文件名合法可下载；含非法字符的方案名被清洗
  - 实现：`app/report/filenames.py` + `app/api/report.py`（下载仅允许 basename 防目录穿越）

- [x] T7.7 图表缺失自动补生成
  - 报告所需图表未生成时自动调用 M3 生成后嵌入
  - 验收：仅传计算结果时报告仍含全部图表
  - 实现：`app/services/report_service.py` `_ensure_chart_images`（光谱/结构/匹配三图，单图失败占位不阻断）

- [x] T7.8 单元与接口测试
  - `tests/test_services/test_report_service.py`、`tests/test_api/test_report.py`
  - 验收：测试全部通过
  - 结果：全项目 285 passed / 96% / ruff 0 / mypy 0

## 完成定义
- [x] 全部任务勾选完成
- [x] PDF/Word 双格式 × 中英双语均可导出成功（真实渲染测试：%PDF- 头校验、docx 重开校验）
