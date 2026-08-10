# 传输矩阵法（TMM）算法研究文档

> 研究性文档，对应项目光学计算管线的算法设计与验证。
> 图表文件位于 `doc/study/figures/`，数据文件位于 `doc/study/data/`。

---

## 1. TMM 算法综述

### 1.1 基本原理

传输矩阵法（Transfer Matrix Method, TMM）用 2×2 特征矩阵描述电磁波在**多层平行平面结构**中的传播：光在每一层内传播一段距离（相位厚度 δ_j），在每一层界面发生反射/透射（界面矩阵），整层结构的响应等于各矩阵依次相乘。由总矩阵即可求出整个堆栈的反射率 R、透射率 T 与吸收率 A（A = 1 − R − T）。

**关键物理量：**

| 符号 | 含义 |
|---|---|
| ñ_j = n_j + i·k_j | 第 j 层复折射率（n 实部、k 消光系数） |
| d_j | 第 j 层厚度 |
| λ | 真空波长 |
| θ_j | 第 j 层内（可能为复数）传播角 |
| δ_j | 相位厚度，(2π/λ)·ñ_j·d_j·cosθ_j |
| P_j | 层内单程透过率，exp(−4π·d·Im(n·cosθ)/λ) |
| n₀ / n_out | 入射介质 / 出射介质折射率 |

### 1.2 核心概念

**n₀ 与 n_out**：入射侧（光来自的方向）与出射侧介质的折射率。空气通常取 n₀ = 1.0；出射介质可为空气或基底，如玻璃 n_out ≈ 1.5。它们参与菲涅耳系数计算并决定最外层界面反射，是堆栈的"边界条件"。

**相位厚度 δ_j**：光在层内往返一次的相位累积。δ 越大，干涉条纹越密；k≠0 时 δ 为复数，实部决定相位、虚部决定衰减（吸收）。

**斯涅耳定律（角度递推）**：各层角度满足不变量 n₀·sinθ₀ = ñ₁·sinθ₁ = …。n 为复数时角度也是复数，用复数三角（scimath）计算。该不变量用于：求各层 cosθ（进相位厚度）、求界面处的菲涅耳系数、判断全反射/衰减波。

**相干与非相干**：光在层内往返的"干涉能力"取决于吸收衰减程度。单程透过率 P = exp(−4π·d·Im(n·cosθ)/λ)：P 接近 1 说明层几乎透明，多次反射会干涉（相干 'c'）；P 很小说明光在到达另一界面前沿途被吸收殆尽，多次反射不会干涉（非相干 'i'）。**本项目判据：P < 0.01 → 非相干层。**

### 1.3 计算流程（本项目光学管线）

见 `backend/app/algorithms/optical_pipeline.py`：

1. **输入校验**：`validate_rt_inputs` 检查 n/d/λ/角度/偏振合法性（非负厚度、正折射率等）；
2. **构造完整堆栈**：入射介质 + 各层 + 出射介质（n_list、d_list，两端厚度为 ∞）；
3. **求各层角度**：`list_snell` 按斯涅耳定律递推（复数角度）；
4. **判定相干性**：`decide_coherency` 逐层按单程透过率阈值判定 'c'/'i'；
5. **计算 R/T/A**：
   - 全部相干 → 单堆栈 `coh_tmm`（算法名 `"tmm"`）；
   - 存在非相干层 → `inc_tmm` 部分相干计算（算法名 `"incoherent"`），coherency 列表首尾补 'i'（入射/出射介质恒为非相干）；
6. **稳定性自检**：能量守恒容差（默认 0.005）等；失败且存在非相干层时全层按非相干重算一次；仍失败抛业务错误。

**插值机制**（`interpolation.py`）：n 采用对数-对数插值，k 采用线性插值；查询波长超出数据范围时以端点值外推。

### 1.4 适用条件（"合同条款"）

TMM 的成立前提（满足越多，结果越可信）：

1. 结构为**多层平行平面**，层界面理想平整、无粗糙度；
2. 各层内部光学常数**均匀**（或可分段均匀）；
3. 入射光为**准直平面波**（或近似）；
4. 层内介质**各向同性**（双折射材料需特殊处理）；
5. 忽略**散射**（或已折入有效 k）；
6. 层厚与波长**同量级或更大**；厚度远小于波长（亚波长纳米结构）时需改用有效介质/严格电磁方法；
7. 各层**厚度已知且确定**，相干性判定（P 阈值）成立；
8. 入射角与偏振（s/p）**固定**；
9. 界面**无自由电荷/电流**（常规介质均满足）。

### 1.5 复合材料光学性能图表

| 图 | 内容 |
|---|---|
| [fig01_materials.png](figures/fig01_materials.png) | 材料光学常数（n/k 随波长） |
| [fig02_thickness.png](figures/fig02_thickness.png) | 膜厚对 T/R/A 的影响 |
| [fig03_angle.png](figures/fig03_angle.png) | 入射角对 T/R/A 的影响 |
| [fig04_multilayer.png](figures/fig04_multilayer.png) | 4 层 λ/4 膜堆多层干涉设计（nH=2.30 / nL=1.46） |
| [fig05_angle_wl_map.png](figures/fig05_angle_wl_map.png) | 波长–入射角二维透过率图（PE 100 μm） |
| [fig06_coherent_incoherent.png](figures/fig06_coherent_incoherent.png) | 相干/非相干计算对比 |
| [fig07_validation.png](figures/fig07_validation.png) | 验证：能量守恒等自检 |
| [fig08_pvk_psc_reflectance.png](figures/fig08_pvk_psc_reflectance.png) | 复刻文献反射率曲线（见附录 C） |

---

## 2. 项目实现

### 2.1 光学管线（optical_pipeline.py）

唯一光学内核为内嵌参考库 `tmm_reference.py`（tmm v0.2.0 vendored，GPLv3）：

- 单程透过率阈值判定相干性：P = exp(−4π·d·Im(n·cosθ)/λ) < **0.01** 判为非相干层；
- 全部相干 → `coh_tmm` 一次算完（算法名 `"tmm"`）；
- 存在非相干层 → `inc_tmm` 部分相干计算（算法名 `"incoherent"`）；
- 稳定性自检失败且存在非相干层时，全层按非相干重算一次；仍失败抛业务错误。

### 2.2 内嵌参考库（tmm_reference.py）

核心函数：`snell` / `list_snell`（角度递推）、`interface_r` / `interface_t`（菲涅耳系数）、`coh_tmm`（全相干主函数）、`inc_tmm`（部分相干主函数，`inc_group_layers` 分组聚合）、`absorp_in_each_layer`（各层吸收）。参考库约定入射/出射介质恒为 'i'（非相干），调用方传入的 c_list 首尾为 'i'。

### 2.3 旧算法对照

旧实现（`tmm.py` / `smatrix.py` / `incoherent.py`）保留作为对照，验证测试保留，确保新管线与参考库输出一致。

---

## 3. 参考文献（2018–2026）

1. Bojar, A. et al. Optical simulations and optimization of perovskite/CI(G)S tandem solar cells using the transfer matrix method. *J. Phys. Energy* **5**, 024006 (2023). doi:10.1088/2515-7655/accf34
2. David, J. et al. Optical constants of spin-coated thin films of LLDPE determined by spectroscopic ellipsometry. *Opt. Mater. Express* **12**, 2168 (2022). doi:10.1364/OME.458667
3. Zhang, W. et al. Optical constants of polyethylene terephthalate films in the range 0.4–20 μm. *Appl. Opt.* **59**, 2337 (2020). doi:10.1364/AO.383831
4. Zhang, W. et al. (2020). Optical constants of PVC and PET. *J. Quant. Spectrosc. Radiat. Transf.* **252**, 107063 (2020). doi:10.1016/j.jqsrt.2020.107063
5. Balocco, C. et al. Experimental transmittance of polyethylene films in the solar and infrared wavelengths. *Solar Energy* **165**, 199 (2018). doi:10.1016/j.solener.2018.03.011
6. Jiang, S. et al. Micro-structured polyethylene film as an optically selective and self-cleaning layer. *Nanophotonics* **12**, 2251 (2023). doi:10.1515/nanoph-2023-0198
7. Franco, A. et al. Radiometric, mechanical and agronomic characterization of four commercial polymeric films for greenhouse applications. *Appl. Sci.* **13**, 13098 (2023). doi:10.3390/app132413098
8. Al-Madani, A. et al. Assessing the effectiveness of reflective and diffusive polyethylene films as greenhouse covers in arid environments. *Agronomy* **14**, 1082 (2024). doi:10.3390/agronomy14051082
9. Hoque, M. et al. Visibly opaque polyolefin sheets while preserving infrared transparency. *Micromachines* **16**, 178 (2025). doi:10.3390/mi16020178
10. Barzic, A. et al. Versatile adjustment of LDPE properties for optical components. *Polymers* **17**, 578 (2025). doi:10.3390/polym17050578

**补充参考：**

- Byrnes, S. J. Multilayer optical calculations. arXiv:1603.02720 (2016).（TMM 算法经典讲义）
- Vogt, M. et al. Optical constants of EVA encapsulant films. *Energy Procedia* **92**, 523 (2016). doi:10.1016/j.egypro.2016.07.136

---

## 附录 A：基于 refractiveindex.info 的替代材料参数表

用于近似复现 Bojar et al. (2023) 图 2(a) 钙钛矿叠层器件反射率曲线（器件含 C60/SnO2 = 20 nm 层，钙钛矿组分 Cs₀.₀₅MA₀.₁₀FA₀.₈₅Pb(I₀.₉Br₀.₁)₃，Eg = 1.59 eV）。

数据源：refractiveindex.info 数据库（GitHub `polyanskiy/refractiveindex.info-database`，CC0 1.0）。表中 n/k 为可见光典型值区间，逐点数据见对应 yml。

| 层 | 替代材料 | 数据库条目（shelf 路径） | 覆盖波段 | n（可见光典型） | k 量级 |
|---|---|---|---|---|---|
| 基底 | 玻璃（SiO₂） | `main/SiO2` | 0.2–2.5 µm | ~1.46 | 0 |
| 前电极 | ITO | `other/mixed crystals/In2O3-SnO2` | 0.3–2.5 µm | 1.8–2.0 | 10⁻³–10⁻² |
| 电子传输层 | SnO₂ | `main/SnO2` | 0.3–1.5 µm | 1.9–2.1 | ~0 |
| 缓冲层 | C₆₀ | `organic/C60` | 0.4–1.4 µm | ~2.1 | 10⁻² |
| 钙钛矿 | CsMAFA-Pb(I,Br)₃ | 有机钙钛矿条目（**Phillips 2015**，300–1501 nm） | 0.3–1.5 µm | 2.3–2.5 | 10⁻²–10⁻¹ |
| 空穴传输层 | NiO | `main/NiO` | 0.3–2 µm | ~2.2 | 10⁻³ |
| 背电极 | Au | `main/Au` | 0.2–2 µm | 0.2–1.5 | 1–5 |

> 注：PVK 数据采用 Phillips et al. (2015)（覆盖 300–1501 nm），保证复刻波段完整（见附录 C）。

## 附录 B：内置材料光学数据来源（doc/study/data/）

| 材料 | 数据文件 | 来源文献 | 波段 | 点数 |
|---|---|---|---|---|
| 聚乙烯膜（PE） | [pe.yml](data/pe.yml) | David et al. 2022（OME 12, 2168），LLDPE 旋涂膜 | 2–12.3 µm | 514 |
| 低密度聚乙烯膜（LDPE） | [ldpe.yml](data/ldpe.yml) | 同上（与 PE 同源 LLDPE 数据） | 2–12.3 µm | 514 |
| 乙烯-醋酸乙烯酯膜（EVA） | [eva.yml](data/eva.yml) | Vogt et al. 2016（Energy Procedia 92, 523），EVASKY S88 | 0.25–2.5 µm | 226 |
| 聚氯乙烯膜（PVC） | [pvc.yml](data/pvc.yml) | Zhang et al. 2020（JQSRT 252, 107063） | 0.4–20 µm | 617 |
| 聚酯膜（PET） | [pet.yml](data/pet.yml) | Zhang et al. 2020（Appl. Opt. 59, 2337 + JQSRT 252, 107063） | 0.4–20 µm | 617 |

数据均已导入 SQLite 数据库（`data/app.db`，Material / MaterialOptical 表）。超出数据波段范围的查询由插值端点外推处理。

## 附录 C：复刻图 2(a) 反射率曲线

以 Bojar et al. (2023, doi:10.1088/2515-7655/accf34) 图 2(a) 的钙钛矿叠层反射率曲线为复刻目标，采用附录 A 的替代参数表，用本项目光学管线（`optical_pipeline.compute`，全相干）计算反射光谱，并与"文献方法"（手工构造全相干堆栈）对比。

- 计算结果：[fig08_psc_reflectance.csv](data/fig08_psc_reflectance.csv)（列：`wavelength_nm, R_coherent_paper_method, R_pipeline_auto`）
- 对比图：[fig08_pvk_psc_reflectance.png](figures/fig08_pvk_psc_reflectance.png)
- 波段：300–1501 nm（1 nm 步长）
- 验证：两条曲线逐点一致（相对偏差 < 1e-3），证明管线 `compute` 与参考库手工全相干计算等价。
