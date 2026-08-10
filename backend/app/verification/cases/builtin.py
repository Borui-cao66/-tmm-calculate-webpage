"""V1 内置验证算例定义（C1~C7，test.md §5.1）。

算例均为静态声明；C4~C6 引用的数据库材料（PE/EVA）由 loader 在加载时
实时读取光学常数，保证与线上数据一致。
"""

from __future__ import annotations

from app.verification.cases.model import BenchmarkCase, CaseConfig, CaseLayer
from app.verification.common import (
    TRACK_ANALYTIC,
    TRACK_OPENFILTERS,
    TRACK_TMM_LIB,
)

# ---- 材料名（与 seed_data.py 一致）------------------------------------------
MAT_PE = "聚乙烯膜（PE）"
MAT_EVA = "乙烯-醋酸乙烯酯膜（EVA）"

# ---- 解析算例（C1~C3）用小波长范围，降低轨 B 计算成本 -------------------------
# C1~C3 描述为玻璃基底（出射介质 n=1.5），显式指定 n_out 与描述一致。
_ANALYTIC_CONFIG = CaseConfig(
    wavelength_min_nm=400.0,
    wavelength_max_nm=1000.0,
    sample_points=200,
    n_out=1.5,
)

# 典型棚膜算例（C4/C5）用默认全光谱范围（300 nm ~ 25 μm）
_DEFAULT_CONFIG = CaseConfig()

# 多层膜堆（C6）：λ/4 设计，中心波长 600 nm
_ML_N_HI = 2.30  # 高折射率层（类 TiO2）
_ML_N_LO = 1.46  # 低折射率层（类 SiO2）
_ML_CENTER_NM = 600.0
_ML_THICK_HI_NM = _ML_CENTER_NM / (4.0 * _ML_N_HI)  # λ/(4n)
_ML_THICK_LO_NM = _ML_CENTER_NM / (4.0 * _ML_N_LO)

# 强吸收厚层（C7）：与 test_tmm.py 已验证触发失稳的量级一致
_C7_N = 1.5 + 5.0j
_C7_THICKNESS_NM = 1_000_000.0  # 1 mm


def builtin_cases() -> list[BenchmarkCase]:
    """返回全部内置算例 C1~C7。"""
    return [
        BenchmarkCase(
            case_id="C1",
            name="裸界面",
            description="空气 → 玻璃（无膜层），最基础 Fresnel 正确性",
            config=_ANALYTIC_CONFIG,
            layers=(),
            tracks=frozenset({TRACK_ANALYTIC}),
        ),
        BenchmarkCase(
            case_id="C2",
            name="单层透明膜",
            description="空气 / 150nm 膜（n=1.5）/ 玻璃，λ/4 干涉",
            config=_ANALYTIC_CONFIG,
            layers=(CaseLayer(thickness_nm=150.0, n=1.5 + 0.0j),),
            tracks=frozenset({TRACK_ANALYTIC}),
        ),
        BenchmarkCase(
            case_id="C3",
            name="单层吸收膜",
            description="空气 / 200nm 膜（n=2.0+0.1i）/ 玻璃，吸收",
            config=_ANALYTIC_CONFIG,
            layers=(CaseLayer(thickness_nm=200.0, n=2.0 + 0.1j),),
            tracks=frozenset({TRACK_ANALYTIC}),
        ),
        BenchmarkCase(
            case_id="C4",
            name="典型棚膜（单层 PE）",
            description="空气 / PE 100μm / 空气，数据库种子材料",
            config=_DEFAULT_CONFIG,
            layers=(CaseLayer(thickness_nm=100_000.0, material_name=MAT_PE),),
            tracks=frozenset({TRACK_TMM_LIB, TRACK_OPENFILTERS}),
        ),
        BenchmarkCase(
            case_id="C5",
            name="典型棚膜（PE/EVA 共挤）",
            description="空气 / PE 80μm + EVA 60μm / 空气",
            config=_DEFAULT_CONFIG,
            layers=(
                CaseLayer(thickness_nm=80_000.0, material_name=MAT_PE),
                CaseLayer(thickness_nm=60_000.0, material_name=MAT_EVA),
            ),
            tracks=frozenset({TRACK_TMM_LIB, TRACK_OPENFILTERS}),
        ),
        BenchmarkCase(
            case_id="C6",
            name="多层膜堆（λ/4 设计）",
            description="4 层高低折射率交替（1.46/2.30），中心波长 600nm",
            config=_ANALYTIC_CONFIG,
            layers=(
                CaseLayer(thickness_nm=_ML_THICK_HI_NM, n=_ML_N_HI + 0.0j),
                CaseLayer(thickness_nm=_ML_THICK_LO_NM, n=_ML_N_LO + 0.0j),
                CaseLayer(thickness_nm=_ML_THICK_HI_NM, n=_ML_N_HI + 0.0j),
                CaseLayer(thickness_nm=_ML_THICK_LO_NM, n=_ML_N_LO + 0.0j),
            ),
            tracks=frozenset({TRACK_ANALYTIC, TRACK_TMM_LIB, TRACK_OPENFILTERS}),
        ),
        BenchmarkCase(
            case_id="C7",
            name="强吸收厚层",
            description="空气 / 1mm 厚吸收层（n=1.5+5.0i），期望触发降级链",
            config=CaseConfig(
                wavelength_min_nm=400.0,
                wavelength_max_nm=1000.0,
                sample_points=50,
            ),
            layers=(CaseLayer(thickness_nm=_C7_THICKNESS_NM, n=_C7_N),),
            tracks=frozenset(),
            expect_degrade=True,
        ),
    ]
