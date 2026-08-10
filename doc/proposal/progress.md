# 验证系统总体进度 — 任务进度总表

> 更新日期：2026-08-07
> 说明：勾选 = 模块所有子任务完成并通过测试。
> 依据需求文档：`doc/proposal/test.md`；详细设计：`doc/proposal/detailed-design.md`

## 模块完成状态

- [x] V0 编排器（[v0-runner.md](./v0-runner.md)）
  - 状态：✅ 已完成（10 passed ｜ mypy+ruff 0 ｜ 真实 CLI 端到端 PASS）｜ 前置：V1~V5 ｜ 阻塞：无（OpenFilters 真实数据后续补充）
- [x] V1 算例库（[v1-cases.md](./v1-cases.md)）
  - 状态：✅ 已完成（11 passed ｜ mypy+ruff 0）｜ 前置：无 ｜ 阻塞：无
- [x] V2 解析基准（[v2-analytic.md](./v2-analytic.md)）
  - 状态：✅ 已完成（23 passed ｜ mypy+ruff 0）｜ 前置：无 ｜ 阻塞：无
- [x] V3 参考基准接入（[v3-reference.md](./v3-reference.md)）
  - 状态：✅ 已完成（35 passed ｜ mypy+ruff 0 ｜ tmm 0.2.0 已安装）｜ 前置：无 ｜ 阻塞：无（OpenFilters 真实数据后续补充）
- [x] V4 对比统计（[v4-compare.md](./v4-compare.md)）
  - 状态：✅ 已完成（44 passed ｜ mypy+ruff 0）｜ 前置：V1 数据结构 ｜ 阻塞：无
- [x] V5 报告生成（[v5-report.md](./v5-report.md)）
  - 状态：✅ 已完成（15 passed ｜ mypy+ruff 0 ｜ PDF 真实渲染验证）｜ 前置：V4 ｜ 阻塞：无

## 推荐实施顺序（依赖驱动）

```
1. 先并行：V1 算例库 / V2 解析基准 / V3 参考基准（均无前置）
   ├── V1 提供数据结构契约（V4 依赖）
2. V4 对比统计（依赖 V1 的 common.py 数据结构）
3. V5 报告生成（依赖 V4 输出）
4. V0 编排器（依赖全部，最后串联）
```

## 变更记录

| 日期 | 变更 |
|------|------|
| 2026-08-07 | 初始建立 6 个模块任务清单与进度总表 |
| 2026-08-07 | V5 报告生成完成：charts 叠图+偏差曲线 / 8 章节 HTML 模板（图表 base64 内嵌）/ WeasyPrint PDF（SimSun 回退）输出 data/verification_reports，真实 %PDF 渲染验证；V0 编排器完成：runner 复用网页降级链+材料插值解析器+基准缺失跳过+降级记录，CLI run/list-cases/export-reference 与退出码，端到端冒烟全绿 |
