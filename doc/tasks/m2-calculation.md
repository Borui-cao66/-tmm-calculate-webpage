# M2 性能计算模块 — 任务清单

> 对应设计：detailed-design.md §5 M2 / F2
> 依赖：M0（插值、异常）、M1（读材料）
> 前置：M0 完成（M1 可并行）

## 任务清单

- [x] T2.1 热性能混合算法
  - `algorithms/mixing.py`：总厚度、密度加权、比热加权、串联热阻导热（1/k=Σ(d_i/k_i)/d）
  - 单位统一换算（μm/nm/mm → 计算单位）
  - 验收：两层用例手算对比一致（±1e-12）；`pytest test_mixing.py` 通过
  - ✅ 完成：mixing.py + 9 个测试通过（2026-08-06）

- [x] T2.2 TMM 核心（垂直入射）
  - `algorithms/tmm.py`：Fresnel 界面矩阵 + 传播矩阵连乘，输出 R/T/A
  - 输入：层复折射率列表 + 波长 + 出射介质折射率（默认 1.5 可配）
  - 验收：单层薄膜 R/T 与解析 Fresnel 公式对比误差 < 1e-6；R+T+A=1（±1e-10）
  - ✅ 完成：单层/多层测试全部通过，含吸收层 Fresnel 对比（2026-08-06）

- [x] T2.3 TMM 斜入射（TE/TM）
  - 入射角 0~90° 分 s/p 偏振计算，角度由配置传入
  - 验收：θ=0 与垂直入射结果一致；θ=45° 时 R_s≠R_p 且物理合理
  - ✅ 完成：斜入射 4 个测试通过（2026-08-06）

- [x] T2.4 稳定性自检
  - 每波长检测：结果有限、0≤R,T,A、|R+T+A−1|≤tol（默认 0.005）
  - 不满足则标记该波长"unstable"并记录原因
  - 验收：强吸收厚层用例能正确触发检测标记
  - ✅ 完成：stability_check + 强吸收溢出触发测试（2026-08-06）

- [x] T2.5 S-matrix 兜底算法
  - `algorithms/smatrix.py`：Redheffer 星积逐层组合（s/p 通用），数值稳定
  - 验收：稳定情况下 S-matrix 与 TMM 结果一致（±1e-8）；病态用例下 S-matrix 结果有限且守恒
  - ✅ 完成：Redheffer 星积 + 病态厚吸收层用例（TMM→NaN，S-matrix 有限且守恒）（2026-08-06）

- [x] T2.6 无干涉近似兜底
  - `algorithms/incoherent.py`：各层独立 Fresnel 单层 R/T（含吸收），无干涉功率组合
  - 验收：单层与相干结果数值一致（无干涉时应近似）；多层用例 R+T+A≈1
  - ✅ 完成：透明单层四分之一周期平均恒等（±1e-9）+ 强吸收一致（±1e-3）（2026-08-06）

- [x] T2.7 长波发射率/吸收率
  - `algorithms/kirchhoff.py`：普朗克黑体权重 B(λ,T)，ε=ΣA(λ)B(λ,T)/ΣB(λ,T)，α=ε
  - 长波段默认 8~14μm、黑体温度默认 300K，均走配置
  - 验收：全反射层 ε→0、全吸收层 ε→1（±1e-3）；手算积分正确
  - ✅ 完成：维恩峰值验证 + 边界 ε→0/ε→1 + 手算梯形核对（2026-08-06）

- [x] T2.8 PAR 指标
  - PAR 段 400~700nm：简单平均透过率 `T_PAR` + McCree 加权 `T_PAR_w`（RQE 数据来自 M5 的 mccree.py，本任务先用临时常量）
  - 验收：T≡0.5 均匀透过时两种指标均≈0.5（±1e-6）
  - ✅ 完成：mccree.py（McCree 1972 RQE 曲线，含来源标注）+ 6 个测试（2026-08-06）

- [x] T2.9 波长网格生成
  - 默认 300~25000nm、300 点线性网格；点数/范围可配置
  - 验收：网格端点与点数正确
  - ✅ 完成：make_wavelength_grid（linear/log）已有测试通过（2026-08-06）

- [x] T2.10 计算编排 service
  - `calculation_service.py`：校验 → 读材料（插值）→ 热性能 → 光学管线（TMM→S-matrix→incoherent 降级链）→ 长波发射率 → PAR → 汇总
  - `degraded` 结果记录：触发条件、采用算法、波长范围（含 extrapolation / missing_band）
  - 波长网格未覆盖长波/PAR 波段时，`longwave`/`par` 置 None 并以 `missing_band` 事件说明
  - 验收：正常用例全链路输出完整；构造病态用例验证降级链生效且标注清晰
  - ✅ 完成：编排全链路 + 16 个测试通过（2026-08-06）

- [x] T2.11 参数校验
  - 层数 1~10、厚度>0、材料存在、光学数据覆盖目标波长区间
  - 验收：非法输入返回中文提示（422）
  - ✅ 完成：_validate_layers + 正反例测试通过（2026-08-06）

- [x] T2.12 计算 API
  - POST `/api/calculation`（执行计算返回完整结果）
  - POST `/api/calculation/validate`（仅校验不计算）
  - 验收：接口返回结构与设计一致；`tests/test_api/test_calculation.py` 通过
  - ✅ 完成：两个接口 + 8 个测试通过（2026-08-06）

## 完成定义
- 全部任务勾选完成
- `pytest tests/test_algorithms`（tmm/smatrix/incoherent/mixing/kirchhoff）全部通过
- 单次计算（10层×300点）响应 < 3s
