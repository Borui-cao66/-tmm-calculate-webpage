# M4 记录与历史对比模块 — 任务清单

> 对应设计：detailed-design.md §5 M4 / F4
> 依赖：M0、M2（结果结构）、M3（对比图）
> 前置：M0 完成；M2 结构定型后可并行

## 任务清单

- [x] T4.1 记录保存
  - POST `/api/records`：接收计算上下文（layers+config+results），落库 records + record_layers + optical_summary
  - 全光谱数组不落库，仅存汇总指标（见设计 §4.6）
  - 验收：保存后可按 id 完整读回结构与汇总
  - ✅ 完成：RecordSaveIn + save_record（事务）+ POST/GET 详情 + 材料引用校验（2026-08-06）

- [x] T4.2 记录管理
  - GET `/api/records?keyword=` 列表（含 summary 摘要）
  - GET `/api/records/{id}` 详情（含层结构）
  - PUT `/api/records/{id}` 重命名
  - DELETE `/api/records/{id}` 删除
  - 验收：CRUD 全流程；删除同时清理本记录生成的图表文件
  - ✅ 完成：列表（含指标摘要）/详情（层含材料名）/重命名/删除+图表文件清理（2026-08-06）

- [x] T4.3 公共指标表提取
  - 从 record 提取统一指标集：总厚度、密度、比热容、导热、长波发射率/吸收率、PAR 平均/加权透过率、分段平均透过率、最佳匹配作物与得分
  - 验收：指标集字段完整、数值与原始结果一致
  - ✅ 完成：METRIC_KEYS（12 个数值键，与图表 i18n 键一致）+ extract_metrics + best_match（2026-08-06）

- [x] T4.4 两两对比
  - POST `/api/records/compare/pair`（body: [id1, id2]）
  - 返回并排表格数据（差异值 + 差异百分比）+ 调用 M3 生成对比图
  - 验收：指标差异计算正确；图表生成成功
  - ✅ 完成：PairCompareRow 表格 + M3 对比图（中英标注，?language= 控制）（2026-08-06）

- [x] T4.5 多记录汇总对比
  - POST `/api/records/compare/multi`（body: [ids] 或空=全部）
  - 返回指标矩阵（行=记录、列=指标），支持按指标排序
  - 汇总对比图（分组柱状/热力图）
  - 验收：矩阵与排序正确；图表生成成功
  - ✅ 完成：指标矩阵 + sort_by 降序排序（None 置底）+ M3 汇总对比图（2026-08-06）

- [x] T4.6 单元与接口测试
  - `tests/test_services/test_record_service.py`、`tests/test_api/test_records.py`
  - 验收：测试全部通过
  - ✅ 完成：service 6 个 + API 16 个测试；完整门禁 194 passed / 97% / mypy+ruff 0（2026-08-06）

## 完成定义
- 全部任务勾选完成
- 两两对比与多记录汇总对比均可通过 API 验证
