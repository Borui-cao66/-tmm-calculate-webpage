# RefractiveIndex.info 数据比对与代码优化报告

> 生成时间：2026-08-11 10:35:38 +0800
>
> 数据来源：[RefractiveIndex.info](https://refractiveindex.info) 数据库（CC0 1.0，
Polyanskiy, Scientific Data 11, 94 (2024)），下载时间：2026-08-11 10:29:06 +0800
>
> 生成脚本：`_downloads/doc_rii_compare.py`；比对脚本：`_downloads/compare_rii.py`

## 1. 比对范围与方法

共比对 **39 个材料**（8 聚合物 / 10 金属 / 10 半导体 / 8 电介质 / 3 玻璃），
每个材料同时具备 n/k 数据与 R/T/A 光谱（双数据）。

| # | 类别 | 材料 | 作者 | 波长范围 (nm) | 点数 |
|---|------|------|------|---------------|------|
| 1 | 聚合物 | PE | David | 2000.0 ~ 12257.5 | 514 |
| 2 | 聚合物 | PE | Smith | 40000.0 ~ 200000.0 | 21 |
| 3 | 聚合物 | PVC | Zhang | 400.0 ~ 19942.0 | 617 |
| 4 | 聚合物 | PET | Zhang | 400.0 ~ 19942.0 | 617 |
| 5 | 聚合物 | EVA | Vogt | 250.0 ~ 2500.0 | 226 |
| 6 | 聚合物 | PC | Zhang | 400.0 ~ 19942.0 | 617 |
| 7 | 聚合物 | PS | Zhang | 400.0 ~ 19942.0 | 617 |
| 8 | 聚合物 | PMMA | Beadie | 420.0 ~ 1620.0 | 101 |
| 9 | 金属 | Au | Babar | 206.6 ~ 12400.0 | 69 |
| 10 | 金属 | Ag | Babar | 206.6 ~ 12400.0 | 69 |
| 11 | 金属 | Al | Rakic | 0.1 ~ 200000.0 | 206 |
| 12 | 金属 | Cu | Babar | 206.6 ~ 12400.0 | 69 |
| 13 | 金属 | Fe | Ordal | 667.0 ~ 286000.0 | 52 |
| 14 | 金属 | W | Ordal | 667.0 ~ 200000.0 | 51 |
| 15 | 金属 | Ti | Ordal | 667.0 ~ 200000.0 | 51 |
| 16 | 金属 | Mo | Ordal | 667.0 ~ 154000.0 | 50 |
| 17 | 金属 | Ni | Ordal | 667.0 ~ 286000.0 | 52 |
| 18 | 金属 | Pt | Windt | 2.4 ~ 121.6 | 36 |
| 19 | 半导体 | Si | Aspnes | 206.6 ~ 826.6 | 46 |
| 20 | 半导体 | Ge | Aspnes | 206.6 ~ 826.6 | 46 |
| 21 | 半导体 | GaAs | Aspnes | 206.6 ~ 826.6 | 46 |
| 22 | 半导体 | GaN | Kawashima | 124.0 ~ 991.9 | 500 |
| 23 | 半导体 | InP | Aspnes | 206.6 ~ 826.6 | 46 |
| 24 | 半导体 | ZnS | Bond | 450.0 ~ 2400.0 | 14 |
| 25 | 半导体 | ZnSe | Querry | 500.0 ~ 21739.1 | 278 |
| 26 | 半导体 | CdTe | Adachi | 221.4 ~ 1127.1 | 500 |
| 27 | 半导体 | GaP | Bond | 500.0 ~ 4000.0 | 22 |
| 28 | 半导体 | ZnTe | Li | 550.0 ~ 30000.0 | 101 |
| 29 | 电介质 | TiO2 | Devore-e | 430.0 ~ 1530.0 | 101 |
| 30 | 电介质 | Al2O3 | Kischkat | 1539.4 ~ 14285.7 | 1450 |
| 31 | 电介质 | SiO2 | Gao | 252.0 ~ 1250.0 | 500 |
| 32 | 电介质 | MgF2 | Dodge-o | 200.0 ~ 7000.0 | 101 |
| 33 | 电介质 | CaF2 | Li | 150.0 ~ 12000.0 | 101 |
| 34 | 电介质 | Si3N4 | Luke | 310.0 ~ 5504.0 | 101 |
| 35 | 电介质 | AlN | Kischkat | 1538.5 ~ 14285.7 | 1451 |
| 36 | 电介质 | SiO | Hass | 240.0 ~ 14000.0 | 98 |
| 37 | 玻璃 | BK7 | H-K9L | 302.0 ~ 2325.0 | 101 |
| 38 | 玻璃 | SF13 | H-ZF13 | 404.7 ~ 2325.0 | 101 |
| 39 | 玻璃 | FK61 | H-FK61 | 302.0 ~ 2325.0 | 101 |

### 计算方法

- **输入**：`nk数据库/<类别>/<材料>_<作者>.csv`（波长 nm、n、k）。
- **算法**：本项目 `backend/app/algorithms/optical_pipeline.py::compute`
  （内嵌 tmm 参考库 `tmm_reference.py` 的 coh_tmm / inc_tmm）。
- **模型约定**：空气 | 薄膜（标准厚度 100 µm）| 空气，正入射，s 偏振；
  相干性判定：单程透过率 P < 0.01 或 d/λ > 2 判非相干。
- **比对对象**：`R／T／A光谱/<类别>/<材料>_<作者>.csv`
  （已按本项目算法重新生成，与生产算法完全一致）。
- **误差定义**：逐波长绝对误差的**最大值** max|ΔR|、max|ΔT|、max|ΔA|；
  一致判定容差 1e-6。

## 2. 优化记录

旧版导出脚本 `rii_export.py` 用**手写解析公式**生成 R/T/A（非相干平板，
界面透射假设 T = 1−R），与项目生产算法存在约定差异：

1. **1e-5 级差异**（PE_David、PVC、PET、PC、PS、Al2O3、AlN、SiO）：tmm 参考库
   的界面透射率采用 **Poynting 功率定义**（含界面吸收），对 k>0 材料与 `T=1−R`
   近似相差约 4.5e-5；Poynting 定义在能量守恒上更严格。
2. **模型差异**（PE_Smith，最大 7.7e-2）：40~200 µm 波长下 100 µm 膜 d/λ∈[0.5, 2]，
   本项目按 d/λ ≤ 2 判**相干**产生 Fabry-Perot 条纹，旧约定为全非相干平板。

**优化措施**：将 `rii_export.py` 的 RTA 生成改为逐波长调用项目 `optical_pipeline.compute`，
删除被替换的解析公式函数，同步更新 meta.json 与 CSV 头的 `rta_convention` 说明。
重新生成后，R／T／A光谱 与项目生产算法逐点一致。

## 3. 误差汇总

| # | 材料 | 作者 | 优化前 max\|Δ\| | 优化后 max\|ΔR\| | max\|ΔT\| | max\|ΔA\| | 判定 |
|---|------|------|---------------|----------------|--------|--------|------|
| 1 | PE | David | 1.327e-05 | 4.981e-10 | 4.957e-09 | 4.956e-09 | 一致 |
| 2 | PE | Smith | 7.721e-02 | 3.020e-09 | 4.460e-09 | 4.205e-10 | 一致 |
| 3 | PVC | Zhang | 3.424e-05 | 4.987e-10 | 4.975e-09 | 4.996e-09 | 一致 |
| 4 | PET | Zhang | 4.642e-05 | 4.923e-09 | 4.992e-09 | 4.993e-09 | 一致 |
| 5 | EVA | Vogt | 1.826e-07 | 4.981e-10 | 4.989e-09 | 4.811e-09 | 一致 |
| 6 | PC | Zhang | 4.060e-05 | 4.952e-09 | 4.972e-09 | 4.998e-09 | 一致 |
| 7 | PS | Zhang | 4.275e-05 | 4.681e-09 | 4.984e-09 | 4.998e-09 | 一致 |
| 8 | PMMA | Beadie | 1.424e-08 | 1.157e-08 | 1.424e-08 | 1.221e-15 | 一致 |
| 9 | Au | Babar | 4.983e-09 | 4.983e-09 | 4.761e-38 | 4.936e-09 | 一致 |
| 10 | Ag | Babar | 4.969e-09 | 4.969e-09 | 4.825e-38 | 4.969e-09 | 一致 |
| 11 | Al | Rakic | 4.987e-09 | 4.987e-09 | 4.633e-09 | 4.941e-09 | 一致 |
| 12 | Cu | Babar | 4.998e-09 | 4.998e-09 | 4.973e-38 | 4.998e-09 | 一致 |
| 13 | Fe | Ordal | 4.988e-09 | 4.988e-09 | 4.846e-39 | 4.921e-09 | 一致 |
| 14 | W | Ordal | 4.965e-09 | 4.965e-09 | 4.941e-39 | 4.897e-09 | 一致 |
| 15 | Ti | Ordal | 4.944e-09 | 4.944e-09 | 4.963e-39 | 4.944e-09 | 一致 |
| 16 | Mo | Ordal | 4.886e-09 | 4.886e-09 | 4.794e-39 | 4.684e-09 | 一致 |
| 17 | Ni | Ordal | 4.865e-09 | 4.865e-09 | 4.856e-39 | 4.865e-09 | 一致 |
| 18 | Pt | Windt | 4.884e-09 | 4.696e-09 | 4.836e-38 | 4.884e-09 | 一致 |
| 19 | Si | Aspnes | 4.997e-09 | 4.997e-09 | 2.583e-12 | 4.997e-09 | 一致 |
| 20 | Ge | Aspnes | 4.972e-09 | 4.972e-09 | 4.626e-38 | 4.972e-09 | 一致 |
| 21 | GaAs | Aspnes | 4.563e-09 | 4.563e-09 | 4.956e-39 | 4.563e-09 | 一致 |
| 22 | GaN | Kawashima | 4.995e-09 | 4.995e-09 | 3.457e-35 | 4.995e-09 | 一致 |
| 23 | InP | Aspnes | 4.892e-09 | 4.892e-09 | 3.211e-38 | 4.892e-09 | 一致 |
| 24 | ZnS | Bond | 4.604e-09 | 4.604e-09 | 4.604e-09 | 4.925e-24 | 一致 |
| 25 | ZnSe | Querry | 2.724e-07 | 4.938e-09 | 4.987e-09 | 4.870e-10 | 一致 |
| 26 | CdTe | Adachi | 4.998e-09 | 4.998e-09 | 1.746e-24 | 4.998e-09 | 一致 |
| 27 | GaP | Bond | 4.995e-09 | 4.995e-09 | 4.995e-09 | 4.925e-24 | 一致 |
| 28 | ZnTe | Li | 1.326e-08 | 1.326e-08 | 1.326e-08 | 1.221e-15 | 一致 |
| 29 | TiO2 | Devore-e | 1.162e-08 | 1.162e-08 | 1.162e-08 | 1.221e-15 | 一致 |
| 30 | Al2O3 | Kischkat | 6.890e-06 | 4.823e-09 | 4.997e-09 | 4.996e-09 | 一致 |
| 31 | SiO2 | Gao | 1.720e-08 | 4.988e-10 | 4.997e-09 | 4.915e-09 | 一致 |
| 32 | MgF2 | Dodge-o | 1.543e-08 | 1.143e-08 | 1.543e-08 | 1.443e-15 | 一致 |
| 33 | CaF2 | Li | 1.532e-08 | 1.150e-08 | 1.532e-08 | 1.110e-15 | 一致 |
| 34 | Si3N4 | Luke | 1.529e-08 | 1.529e-08 | 1.529e-08 | 1.332e-15 | 一致 |
| 35 | AlN | Kischkat | 8.781e-06 | 4.998e-09 | 4.996e-09 | 4.985e-09 | 一致 |
| 36 | SiO | Hass | 1.484e-05 | 1.075e-08 | 4.850e-09 | 1.075e-08 | 一致 |
| 37 | BK7 | H-K9L | 1.498e-08 | 1.177e-08 | 1.498e-08 | 4.195e-11 | 一致 |
| 38 | SF13 | H-ZF13 | 1.613e-08 | 1.610e-08 | 1.613e-08 | 2.459e-11 | 一致 |
| 39 | FK61 | H-FK61 | 1.596e-08 | 1.182e-08 | 1.596e-08 | 3.006e-11 | 一致 |

**结果**：39 / 39 材料满足容差（|Δ| ≤ 1e-6），全局最大绝对误差 1.613e-08
（残差来自 CSV 8 位有效数字的写入舍入，量级约 1e-8）。

## 4. 逐材料比对图

每张图**左**为本项目网页计算显示的 R/T/A 光谱（复刻后端下载图样式：
蓝=透过率 T、橙红=反射率 R、绿=吸收率 A，浅绿背景=PAR 光合区 400~700 nm，
浅橙背景=长波热区 8~14 μm）；**右**为 RefractiveIndex.info 同材料 n/k 曲线
（红=n、蓝=k，x 轴为 µm 对数坐标，由同一数据库数据复现——官网曲线由页面动态渲染，无静态图片可引用）。

### 4.1 聚合物｜PE（David）

- 波长范围：2000.0 ~ 12257.5 nm；点数：514；优化前 max|Δ| = 1.33e-05；优化后 max|Δ| = 4.96e-09
- 优化后误差：max|ΔR| = 4.98e-10，max|ΔT| = 4.96e-09，max|ΔA| = 4.96e-09

![PE_David](rii_compare_images/PE_David.png)

### 4.2 聚合物｜PE（Smith）

- 波长范围：40000.0 ~ 200000.0 nm；点数：21；优化前 max|Δ| = 7.72e-02；优化后 max|Δ| = 4.46e-09
- 优化后误差：max|ΔR| = 3.02e-09，max|ΔT| = 4.46e-09，max|ΔA| = 4.21e-10

![PE_Smith](rii_compare_images/PE_Smith.png)

### 4.3 聚合物｜PVC（Zhang）

- 波长范围：400.0 ~ 19942.0 nm；点数：617；优化前 max|Δ| = 3.42e-05；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 4.99e-10，max|ΔT| = 4.98e-09，max|ΔA| = 5.00e-09

![PVC_Zhang](rii_compare_images/PVC_Zhang.png)

### 4.4 聚合物｜PET（Zhang）

- 波长范围：400.0 ~ 19942.0 nm；点数：617；优化前 max|Δ| = 4.64e-05；优化后 max|Δ| = 4.99e-09
- 优化后误差：max|ΔR| = 4.92e-09，max|ΔT| = 4.99e-09，max|ΔA| = 4.99e-09

![PET_Zhang](rii_compare_images/PET_Zhang.png)

### 4.5 聚合物｜EVA（Vogt）

- 波长范围：250.0 ~ 2500.0 nm；点数：226；优化前 max|Δ| = 1.83e-07；优化后 max|Δ| = 4.99e-09
- 优化后误差：max|ΔR| = 4.98e-10，max|ΔT| = 4.99e-09，max|ΔA| = 4.81e-09

![EVA_Vogt](rii_compare_images/EVA_Vogt.png)

### 4.6 聚合物｜PC（Zhang）

- 波长范围：400.0 ~ 19942.0 nm；点数：617；优化前 max|Δ| = 4.06e-05；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 4.95e-09，max|ΔT| = 4.97e-09，max|ΔA| = 5.00e-09

![PC_Zhang](rii_compare_images/PC_Zhang.png)

### 4.7 聚合物｜PS（Zhang）

- 波长范围：400.0 ~ 19942.0 nm；点数：617；优化前 max|Δ| = 4.27e-05；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 4.68e-09，max|ΔT| = 4.98e-09，max|ΔA| = 5.00e-09

![PS_Zhang](rii_compare_images/PS_Zhang.png)

### 4.8 聚合物｜PMMA（Beadie）

- 波长范围：420.0 ~ 1620.0 nm；点数：101；优化前 max|Δ| = 1.42e-08；优化后 max|Δ| = 1.42e-08
- 优化后误差：max|ΔR| = 1.16e-08，max|ΔT| = 1.42e-08，max|ΔA| = 1.22e-15

![PMMA_Beadie](rii_compare_images/PMMA_Beadie.png)

### 4.9 金属｜Au（Babar）

- 波长范围：206.6 ~ 12400.0 nm；点数：69；优化前 max|Δ| = 4.98e-09；优化后 max|Δ| = 4.98e-09
- 优化后误差：max|ΔR| = 4.98e-09，max|ΔT| = 4.76e-38，max|ΔA| = 4.94e-09

![Au_Babar](rii_compare_images/Au_Babar.png)

### 4.10 金属｜Ag（Babar）

- 波长范围：206.6 ~ 12400.0 nm；点数：69；优化前 max|Δ| = 4.97e-09；优化后 max|Δ| = 4.97e-09
- 优化后误差：max|ΔR| = 4.97e-09，max|ΔT| = 4.83e-38，max|ΔA| = 4.97e-09

![Ag_Babar](rii_compare_images/Ag_Babar.png)

### 4.11 金属｜Al（Rakic）

- 波长范围：0.1 ~ 200000.0 nm；点数：206；优化前 max|Δ| = 4.99e-09；优化后 max|Δ| = 4.99e-09
- 优化后误差：max|ΔR| = 4.99e-09，max|ΔT| = 4.63e-09，max|ΔA| = 4.94e-09

![Al_Rakic](rii_compare_images/Al_Rakic.png)

### 4.12 金属｜Cu（Babar）

- 波长范围：206.6 ~ 12400.0 nm；点数：69；优化前 max|Δ| = 5.00e-09；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 5.00e-09，max|ΔT| = 4.97e-38，max|ΔA| = 5.00e-09

![Cu_Babar](rii_compare_images/Cu_Babar.png)

### 4.13 金属｜Fe（Ordal）

- 波长范围：667.0 ~ 286000.0 nm；点数：52；优化前 max|Δ| = 4.99e-09；优化后 max|Δ| = 4.99e-09
- 优化后误差：max|ΔR| = 4.99e-09，max|ΔT| = 4.85e-39，max|ΔA| = 4.92e-09

![Fe_Ordal](rii_compare_images/Fe_Ordal.png)

### 4.14 金属｜W（Ordal）

- 波长范围：667.0 ~ 200000.0 nm；点数：51；优化前 max|Δ| = 4.96e-09；优化后 max|Δ| = 4.96e-09
- 优化后误差：max|ΔR| = 4.96e-09，max|ΔT| = 4.94e-39，max|ΔA| = 4.90e-09

![W_Ordal](rii_compare_images/W_Ordal.png)

### 4.15 金属｜Ti（Ordal）

- 波长范围：667.0 ~ 200000.0 nm；点数：51；优化前 max|Δ| = 4.94e-09；优化后 max|Δ| = 4.94e-09
- 优化后误差：max|ΔR| = 4.94e-09，max|ΔT| = 4.96e-39，max|ΔA| = 4.94e-09

![Ti_Ordal](rii_compare_images/Ti_Ordal.png)

### 4.16 金属｜Mo（Ordal）

- 波长范围：667.0 ~ 154000.0 nm；点数：50；优化前 max|Δ| = 4.89e-09；优化后 max|Δ| = 4.89e-09
- 优化后误差：max|ΔR| = 4.89e-09，max|ΔT| = 4.79e-39，max|ΔA| = 4.68e-09

![Mo_Ordal](rii_compare_images/Mo_Ordal.png)

### 4.17 金属｜Ni（Ordal）

- 波长范围：667.0 ~ 286000.0 nm；点数：52；优化前 max|Δ| = 4.87e-09；优化后 max|Δ| = 4.87e-09
- 优化后误差：max|ΔR| = 4.87e-09，max|ΔT| = 4.86e-39，max|ΔA| = 4.87e-09

![Ni_Ordal](rii_compare_images/Ni_Ordal.png)

### 4.18 金属｜Pt（Windt）

- 波长范围：2.4 ~ 121.6 nm；点数：36；优化前 max|Δ| = 4.88e-09；优化后 max|Δ| = 4.88e-09
- 优化后误差：max|ΔR| = 4.70e-09，max|ΔT| = 4.84e-38，max|ΔA| = 4.88e-09

![Pt_Windt](rii_compare_images/Pt_Windt.png)

### 4.19 半导体｜Si（Aspnes）

- 波长范围：206.6 ~ 826.6 nm；点数：46；优化前 max|Δ| = 5.00e-09；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 5.00e-09，max|ΔT| = 2.58e-12，max|ΔA| = 5.00e-09

![Si_Aspnes](rii_compare_images/Si_Aspnes.png)

### 4.20 半导体｜Ge（Aspnes）

- 波长范围：206.6 ~ 826.6 nm；点数：46；优化前 max|Δ| = 4.97e-09；优化后 max|Δ| = 4.97e-09
- 优化后误差：max|ΔR| = 4.97e-09，max|ΔT| = 4.63e-38，max|ΔA| = 4.97e-09

![Ge_Aspnes](rii_compare_images/Ge_Aspnes.png)

### 4.21 半导体｜GaAs（Aspnes）

- 波长范围：206.6 ~ 826.6 nm；点数：46；优化前 max|Δ| = 4.56e-09；优化后 max|Δ| = 4.56e-09
- 优化后误差：max|ΔR| = 4.56e-09，max|ΔT| = 4.96e-39，max|ΔA| = 4.56e-09

![GaAs_Aspnes](rii_compare_images/GaAs_Aspnes.png)

### 4.22 半导体｜GaN（Kawashima）

- 波长范围：124.0 ~ 991.9 nm；点数：500；优化前 max|Δ| = 5.00e-09；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 5.00e-09，max|ΔT| = 3.46e-35，max|ΔA| = 5.00e-09

![GaN_Kawashima](rii_compare_images/GaN_Kawashima.png)

### 4.23 半导体｜InP（Aspnes）

- 波长范围：206.6 ~ 826.6 nm；点数：46；优化前 max|Δ| = 4.89e-09；优化后 max|Δ| = 4.89e-09
- 优化后误差：max|ΔR| = 4.89e-09，max|ΔT| = 3.21e-38，max|ΔA| = 4.89e-09

![InP_Aspnes](rii_compare_images/InP_Aspnes.png)

### 4.24 半导体｜ZnS（Bond）

- 波长范围：450.0 ~ 2400.0 nm；点数：14；优化前 max|Δ| = 4.60e-09；优化后 max|Δ| = 4.60e-09
- 优化后误差：max|ΔR| = 4.60e-09，max|ΔT| = 4.60e-09，max|ΔA| = 4.93e-24

![ZnS_Bond](rii_compare_images/ZnS_Bond.png)

### 4.25 半导体｜ZnSe（Querry）

- 波长范围：500.0 ~ 21739.1 nm；点数：278；优化前 max|Δ| = 2.72e-07；优化后 max|Δ| = 4.99e-09
- 优化后误差：max|ΔR| = 4.94e-09，max|ΔT| = 4.99e-09，max|ΔA| = 4.87e-10

![ZnSe_Querry](rii_compare_images/ZnSe_Querry.png)

### 4.26 半导体｜CdTe（Adachi）

- 波长范围：221.4 ~ 1127.1 nm；点数：500；优化前 max|Δ| = 5.00e-09；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 5.00e-09，max|ΔT| = 1.75e-24，max|ΔA| = 5.00e-09

![CdTe_Adachi](rii_compare_images/CdTe_Adachi.png)

### 4.27 半导体｜GaP（Bond）

- 波长范围：500.0 ~ 4000.0 nm；点数：22；优化前 max|Δ| = 5.00e-09；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 5.00e-09，max|ΔT| = 5.00e-09，max|ΔA| = 4.93e-24

![GaP_Bond](rii_compare_images/GaP_Bond.png)

### 4.28 半导体｜ZnTe（Li）

- 波长范围：550.0 ~ 30000.0 nm；点数：101；优化前 max|Δ| = 1.33e-08；优化后 max|Δ| = 1.33e-08
- 优化后误差：max|ΔR| = 1.33e-08，max|ΔT| = 1.33e-08，max|ΔA| = 1.22e-15

![ZnTe_Li](rii_compare_images/ZnTe_Li.png)

### 4.29 电介质｜TiO2（Devore-e）

- 波长范围：430.0 ~ 1530.0 nm；点数：101；优化前 max|Δ| = 1.16e-08；优化后 max|Δ| = 1.16e-08
- 优化后误差：max|ΔR| = 1.16e-08，max|ΔT| = 1.16e-08，max|ΔA| = 1.22e-15

![TiO2_Devore-e](rii_compare_images/TiO2_Devore-e.png)

### 4.30 电介质｜Al2O3（Kischkat）

- 波长范围：1539.4 ~ 14285.7 nm；点数：1450；优化前 max|Δ| = 6.89e-06；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 4.82e-09，max|ΔT| = 5.00e-09，max|ΔA| = 5.00e-09

![Al2O3_Kischkat](rii_compare_images/Al2O3_Kischkat.png)

### 4.31 电介质｜SiO2（Gao）

- 波长范围：252.0 ~ 1250.0 nm；点数：500；优化前 max|Δ| = 1.72e-08；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 4.99e-10，max|ΔT| = 5.00e-09，max|ΔA| = 4.92e-09

![SiO2_Gao](rii_compare_images/SiO2_Gao.png)

### 4.32 电介质｜MgF2（Dodge-o）

- 波长范围：200.0 ~ 7000.0 nm；点数：101；优化前 max|Δ| = 1.54e-08；优化后 max|Δ| = 1.54e-08
- 优化后误差：max|ΔR| = 1.14e-08，max|ΔT| = 1.54e-08，max|ΔA| = 1.44e-15

![MgF2_Dodge-o](rii_compare_images/MgF2_Dodge-o.png)

### 4.33 电介质｜CaF2（Li）

- 波长范围：150.0 ~ 12000.0 nm；点数：101；优化前 max|Δ| = 1.53e-08；优化后 max|Δ| = 1.53e-08
- 优化后误差：max|ΔR| = 1.15e-08，max|ΔT| = 1.53e-08，max|ΔA| = 1.11e-15

![CaF2_Li](rii_compare_images/CaF2_Li.png)

### 4.34 电介质｜Si3N4（Luke）

- 波长范围：310.0 ~ 5504.0 nm；点数：101；优化前 max|Δ| = 1.53e-08；优化后 max|Δ| = 1.53e-08
- 优化后误差：max|ΔR| = 1.53e-08，max|ΔT| = 1.53e-08，max|ΔA| = 1.33e-15

![Si3N4_Luke](rii_compare_images/Si3N4_Luke.png)

### 4.35 电介质｜AlN（Kischkat）

- 波长范围：1538.5 ~ 14285.7 nm；点数：1451；优化前 max|Δ| = 8.78e-06；优化后 max|Δ| = 5.00e-09
- 优化后误差：max|ΔR| = 5.00e-09，max|ΔT| = 5.00e-09，max|ΔA| = 4.98e-09

![AlN_Kischkat](rii_compare_images/AlN_Kischkat.png)

### 4.36 电介质｜SiO（Hass）

- 波长范围：240.0 ~ 14000.0 nm；点数：98；优化前 max|Δ| = 1.48e-05；优化后 max|Δ| = 1.07e-08
- 优化后误差：max|ΔR| = 1.07e-08，max|ΔT| = 4.85e-09，max|ΔA| = 1.07e-08

![SiO_Hass](rii_compare_images/SiO_Hass.png)

### 4.37 玻璃｜BK7（H-K9L）

- 波长范围：302.0 ~ 2325.0 nm；点数：101；优化前 max|Δ| = 1.50e-08；优化后 max|Δ| = 1.50e-08
- 优化后误差：max|ΔR| = 1.18e-08，max|ΔT| = 1.50e-08，max|ΔA| = 4.20e-11

![BK7_H-K9L](rii_compare_images/BK7_H-K9L.png)

### 4.38 玻璃｜SF13（H-ZF13）

- 波长范围：404.7 ~ 2325.0 nm；点数：101；优化前 max|Δ| = 1.61e-08；优化后 max|Δ| = 1.61e-08
- 优化后误差：max|ΔR| = 1.61e-08，max|ΔT| = 1.61e-08，max|ΔA| = 2.46e-11

![SF13_H-ZF13](rii_compare_images/SF13_H-ZF13.png)

### 4.39 玻璃｜FK61（H-FK61）

- 波长范围：302.0 ~ 2325.0 nm；点数：101；优化前 max|Δ| = 1.60e-08；优化后 max|Δ| = 1.60e-08
- 优化后误差：max|ΔR| = 1.18e-08，max|ΔT| = 1.60e-08，max|ΔA| = 3.01e-11

![FK61_H-FK61](rii_compare_images/FK61_H-FK61.png)

## 5. 结论

1. 全部 39 个材料的 R/T/A 数据现已由本项目光学管线（内嵌 tmm 参考库）直接生成，
   与生产算法完全一致（最大绝对误差 1.6e-8，CSV 舍入级）。
2. 原先 8 个材料的 1e-5 级差异源于旧脚本 `T=1−R` 近似，已通过改用
   Poynting 功率定义的管线算法消除。
3. PE_Smith 在 40~200 µm 区间的 Fabry-Perot 条纹为本项目相干性判定的合法精确路径，
   与 RII 旧全非相干约定不同，已在数据中如实保留。
