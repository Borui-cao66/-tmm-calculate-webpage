# M5 作物匹配模块 — 任务清单

> 对应设计：detailed-design.md §5 M5 / F5
> 依赖：M0、M2（计算结果）
> 前置：M0 完成；mccree.py 可独立先行

## 任务清单

- [x] T5.1 作物库 CRUD
  - GET `/api/crops` 列表、POST `/api/crops` 新增（可含需求谱）、PUT `/api/crops/{id}`、DELETE `/api/crops/{id}`
  - crop_spectrum（作物自定义需求谱）读写
  - 验收：CRUD 可用；需求谱保存/读取一致 ✅

- [x] T5.2 McCree 曲线数据
  - `algorithms/mccree.py`：McCree RQE 标准数据点（400~700nm，来源标注 McCree 1972）+ 线性插值函数 + rqe_integral
  - 验收：积分 ∫RQE(λ)dλ 在 400~700nm 为有限正数；数据点文件可追溯来源 ✅

- [x] T5.3 光谱匹配算法
  - `algorithms/matching_algo.py`：贴合度 = 需求谱加权有效透过率 T_eff（幅度因子）× 加权余弦相似度（形状因子，0~100 分）
  - 验收：T≡0→0 分；T≡1→100 分；单点缺失波长插值正常 ✅

- [x] T5.4 环境适应性算法
  - 温度：夜间保温指数 ∝ (1−ε) 映射等效室温，结合作物温度区间评分（区间内 100 分，超出线性衰减）
  - 湿度：作物湿度区间适配 + 用户配置基线分（简化模型，标注说明）
  - 验收：区间内/外得分符合预期；缺温或湿数据时子项标记"未评估" ✅

- [x] T5.5 综合评分与权重
  - `total = w_spec·spectral + w_env·env`，默认 0.5/0.5，权重来自 app_config `match_weights`（无效回退默认并归一化）
  - 验收：权重调整影响总分；配置读取正确 ✅

- [x] T5.6 三级兜底逻辑
  - 无自定义谱 → 用 McCree 默认谱
  - 仅光偏好 → PAR 平均透过率阈值评分（喜光≥80%/中性≥65%/耐阴≥50%，可配）
  - 缺温/湿区间 → 子项跳过、按已评估项归一化
  - 完全无参数 → 标记"数据不足，无法评估"，不参与排序
  - 验收：4 种分支各构造用例验证 ✅

- [x] T5.7 匹配 API
  - POST `/api/match`（body: layers+config 或 record_id，二选一）
  - 返回 `[{crop_id, name, spectral_score, env_score, total_score, evaluated}]` + 权重
  - 验收：接口返回结构正确；`tests/test_api/test_matching.py` 通过 ✅

## 完成定义
- 全部任务勾选完成 ✅
- `pytest tests/test_algorithms/test_matching_algo.py` 通过（29 passed）✅
- 匹配结果可经 API 验证，含兜底分支 ✅（全项目 239 passed ｜ mypy+ruff 0）
