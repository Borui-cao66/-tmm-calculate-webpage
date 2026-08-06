# M1 材料库模块 — 任务清单

> 对应设计：detailed-design.md §5 M1 / F1
> 依赖：M0（数据库、异常）
> 前置：M0 完成

## 任务清单

- [x] T1.1 材料 CRUD 接口
  - GET `/api/materials?keyword=&category=` 列表/检索
  - GET `/api/materials/{id}` 详情（含光学数据）
  - POST `/api/materials` 新增（含光学数据数组）
  - PUT `/api/materials/{id}` 编辑
  - DELETE `/api/materials/{id}` 删除
  - 校验：名称必填、密度/导热/比热为正数、光学数据非空
  - 验收：CRUD 全流程可用，非法输入返回 422 与中文提示
  - ✅ 完成：materials.py CRUD 接口 + 测试通过（2026-08-06）

- [x] T1.2 光学常数读写
  - material_optical 表批量写入（事务）与读取
  - 新增/编辑材料时整体替换光学数据
  - 验收：光学数据保存/读取与提交一致；波长点排序正确
  - ✅ 完成：光学数据批量替换 + 排序测试通过（2026-08-06）

- [x] T1.3 内置材料保护
  - materials 表加 `builtin` 标记；内置材料禁止 DELETE（返回 409 提示"内置材料不可删除，可复制为自定义后修改"）
  - 验收：删除内置材料被拒；自定义材料可删
  - ✅ 完成：builtin 保护 + 409 测试通过（2026-08-06）

- [x] T1.4 删除保护（引用检查）
  - DELETE 前检查 records.record_layers 是否引用；被引用返回 409 与引用案例提示
  - 验收：被历史案例引用的材料删除被拒
  - ✅ 完成：引用检查 + 409 测试通过（2026-08-06）

- [x] T1.5 CSV 导入
  - POST `/api/materials/import`：解析 `wavelength_nm,n,k`（支持 `λ(nm),n,k` 别名）；非法行跳过并计入报告
  - 导入后材料热参数需在界面补填（导入结果标记"待补全"）
  - 验收：正常文件全部导入；含坏行文件返回成功条数+失败行号原因
  - ✅ 完成：CSV 导入 + 坏行报告测试通过（2026-08-06）

- [x] T1.6 导入模板下载
  - GET `/api/materials/import/template` 返回 CSV 模板文件
  - 验收：模板表头正确，可用作导入样例
  - ✅ 完成：模板下载接口测试通过（2026-08-06）

- [x] T1.7 单元与接口测试
  - `tests/test_services/test_material_service.py`：CRUD、校验、删除保护
  - `tests/test_api/test_materials.py`：TestClient 全接口正反例
  - 验收：测试全部通过
  - ✅ 完成：25 个测试全部通过（2026-08-06）

## 完成定义
- 全部任务勾选完成
- 材料库 CRUD/导入/删除保护均可通过 API 验证
