"""验证系统公共数据结构与常量（模块间唯一数据契约）。

各模块（V1~V5）一律通过本模块交换数据，禁止模块间横向直接调用。
数据对象均为 frozen dataclass（不可变、可哈希），便于独立构造与测试。
"""

from __future__ import annotations

from dataclasses import dataclass

# ---- 基准来源标识（tracks 取值）---------------------------------------------
TRACK_ANALYTIC = "analytic"  # 解析公式基准（轨 A）
TRACK_TMM_LIB = "tmm_lib"  # Python tmm 库基准（轨 B）
TRACK_OPENFILTERS = "openfilters"  # OpenFilters 静态数据基准（轨 B）

# ---- 工程精度验收标准（test.md §4）-------------------------------------------
REL_ERR_THRESHOLD = 1e-3  # 相对误差达标阈值
REL_ERR_MAX = 5e-3  # 最大相对误差上限（即使达标率够，超此值仍判 FAIL）
PASS_RATIO_MIN = 0.95  # 达标占比下限
ENERGY_DEV_THRESHOLD = 0.005  # 能量守恒偏差阈值（0.5%）
DIV_EPSILON = 1e-6  # 相对误差分母下限（避免除零）


@dataclass(frozen=True)
class CaseLayer:
    """单个膜层定义。

    n 与 material_name 二选一：内置常数算例填 n（复折射率）；数据库算例
    填 material_name（光学光谱由 runner 按算例网格插值，见 loader）。
    """

    thickness_nm: float
    n: complex | None = None  # 内置常数复折射率 ñ = n + ik
    material_name: str | None = None  # 数据库材料名


@dataclass(frozen=True)
class CaseConfig:
    """算例完整配置快照（报告须包含，保证可复现）。"""

    n0: float = 1.0  # 入射介质折射率（默认空气）
    n_out: float = 1.0  # 出射介质折射率（默认空气：自由薄膜场景）
    angle_deg: float = 0.0  # 入射角（°）
    polarization: str = "s"  # "s" / "p"
    wavelength_min_nm: float = 300.0
    wavelength_max_nm: float = 25_000.0
    sample_points: int = 200
    grid_type: str = "linear"  # "linear" / "log"
    blackbody_temp_k: float = 300.0
    lw_band_min_nm: float = 8_000.0
    lw_band_max_nm: float = 14_000.0


@dataclass(frozen=True)
class BenchmarkCase:
    """一个验证算例。"""

    case_id: str  # "C1"~"C7" 或数据库算例生成 id
    name: str
    description: str
    config: CaseConfig
    layers: tuple[CaseLayer, ...] = ()
    tracks: frozenset[str] = frozenset()  # 该算例可用的基准来源集合
    expect_degrade: bool = False  # 是否期望触发降级链（C7）


@dataclass(frozen=True)
class SpectrumResult:
    """基准来源产出的统一光谱结果（网页与各基准一致的结构）。"""

    wavelengths_nm: tuple[float, ...]
    transmittance: tuple[float, ...]
    reflectance: tuple[float, ...]
    absorptance: tuple[float, ...]


@dataclass(frozen=True)
class ComparisonInput:
    """V4 对比统计的输入。"""

    case_id: str
    reference_name: str  # 基准来源标识（TRACK_* 之一）
    web: SpectrumResult
    reference: SpectrumResult


@dataclass(frozen=True)
class PointDeviation:
    """单波长点的偏差记录。"""

    wavelength_nm: float
    rel_err_t: float  # 透过率相对误差
    rel_err_r: float  # 反射率相对误差
    rel_err_a: float  # 吸收率相对误差
    energy_dev: float  # |R+T+A−1|


@dataclass(frozen=True)
class ComparisonSummary:
    """V4 对比统计的输出（test.md §4 判定）。"""

    reference_name: str
    t_pass_ratio: float  # 达标占比
    t_max_err: float  # 最大相对误差
    r_pass_ratio: float
    r_max_err: float
    a_pass_ratio: float
    a_max_err: float
    energy_max_dev: float  # 最大能量守恒偏差
    pass_: bool  # 综合判定
    failures: tuple[str, ...]  # 超标说明列表（最多前 10 个波长点）
