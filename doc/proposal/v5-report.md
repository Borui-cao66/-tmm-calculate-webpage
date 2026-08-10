# V5 报告生成模块 — 任务清单

> 对应设计：detailed-design.md §5 V5（charts.py、report/）
> 依赖：V4 输出结构；matplotlib、weasyprint
> 前置：V4 完成（图表可先行）

## 任务清单

- [x] V5.1 光谱叠图
  - `app/verification/charts.py`：`overlay_spectrum(web, reference, case_name, reference_name)` → T/R/A 三子图，网页实线 / 基准虚线同色系，返回 base64 data URI（供报告内嵌）
  - 复用现有图表样式（`app/charts/style.py`）
  - 验收：`pytest tests/test_verification/test_v5_charts.py` 通过（返回非空 PNG data URI）

- [x] V5.2 偏差曲线
  - `deviation_curve(web, deviations, case_name, reference_name, tol)`：相对误差曲线（对数纵轴），标注超标点
  - 验收：超标点被标注；无超标时正常渲染

- [x] V5.3 报告 HTML 模板
  - `app/verification/report/template.py`：`render_verification_html(ctx, css_font_stack=...)`，覆盖 test.md §7 全部 8 章节（概述/配置快照/轨A/轨B/衍生指标/降级链/结论/附录）
  - 图表以 base64 内嵌；缺基准时章节标注跳过原因
  - 验收：模板渲染含全部章节标题；缺基准不抛错（`test_v5_report.py`）

- [x] V5.4 PDF 渲染
  - `app/verification/report/renderer.py`：`render_pdf(ctx)` / `write_pdf(ctx, output_path=...)`，`config.register_platform_libraries()` 后 WeasyPrint 渲染
  - 失败回退：SimSun 单一字体栈重渲染一次
  - 输出：`data/verification_reports/verification_YYYYMMDD_HHMMSS.pdf`
  - 验收：固定样例数据渲染 PDF 非空且以 `%PDF` 开头

## 变更记录

| 日期 | 变更 |
|------|------|
| 2026-08-07 | 初始建立任务清单 |
| 2026-08-07 | V5.1/V5.2 完成（charts.py 叠图+偏差曲线）；V5.3 模板重构为 8 章节并内嵌图表；V5.4 renderer.py（WeasyPrint + SimSun 回退 + data/verification_reports 输出）；测试 test_v5_charts.py（4 项）+ test_v5_report.py（11 项，含真实 PDF %PDF 校验） |
