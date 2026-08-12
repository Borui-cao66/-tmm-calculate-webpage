"""性能计算编排服务（M2）。

流程：解析配置 → 校验层结构（T2.11）→ 数据覆盖校验（波长范围必须完全落在
各层材料实测数据覆盖区间内，不做外推）→ 读材料并插值 → 热性能混合 →
光学计算（单程透过率阈值策略，内嵌 TMM 参考库 inc_tmm，逐波长稳定性自检）
→ 长波发射率（基尔霍夫）→ PAR 指标 → 光谱分段汇总 → 组装 CalculationResult。

波长覆盖：仅使用材料实测数据计算；请求范围超出覆盖区间时返回
WAVELENGTH_OUT_OF_RANGE（含可计算范围 min/max 与受限材料）。
降级记录：仅保留非相干层与波段未覆盖（missing_band）两类说明，不再外推。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from app.algorithms.interpolation import interpolate_nk, make_wavelength_grid
from app.algorithms.kirchhoff import emissivity
from app.algorithms.mccree import PAR_MAX_NM, PAR_MIN_NM, par_weighted_transmittance
from app.algorithms.mixing import ThermalInput, compute_thermal, thickness_to_um
from app.algorithms.optical_pipeline import COHERENCY_THRESHOLD
from app.algorithms.optical_pipeline import compute as optical_compute
from app.config import (
    CFG_KEY_ANGLE_INCIDENCE,
    CFG_KEY_BLACKBODY_TEMP,
    CFG_KEY_ENERGY_TOL,
    CFG_KEY_EXIT_MEDIUM_INDEX,
    CFG_KEY_GRID_TYPE,
    CFG_KEY_LW_BAND,
    CFG_KEY_POLARIZATION,
    CFG_KEY_SAMPLE_POINTS,
    CFG_KEY_WAVELENGTH_MAX,
    CFG_KEY_WAVELENGTH_MIN,
    DEFAULT_ANGLE_INCIDENCE_DEG,
    DEFAULT_BLACKBODY_TEMP_K,
    DEFAULT_ENERGY_TOL,
    DEFAULT_EXIT_MEDIUM_INDEX,
    DEFAULT_GRID_TYPE,
    DEFAULT_LW_BAND_MAX_NM,
    DEFAULT_LW_BAND_MIN_NM,
    DEFAULT_SAMPLE_POINTS,
    DEFAULT_WAVELENGTH_MAX_NM,
    DEFAULT_WAVELENGTH_MIN_NM,
    MAX_LAYERS,
)
from app.errors import (
    CALCULATION_FAILED,
    OPTICAL_DATA_INSUFFICIENT,
    VALIDATION_ERROR,
    WAVELENGTH_OUT_OF_RANGE,
    AppError,
)
from app.schemas import (
    CalculationConfigIn,
    CalculationRequest,
    CalculationResult,
    DegradedEvent,
    DegradedInfo,
    LongwaveResult,
    OpticalSpectrum,
    ParResult,
    SpectralSummary,
    ThermalResultOut,
)
from app.services.config_service import get_config
from app.services.material_service import get_optical, get_or_404

if TYPE_CHECKING:
    from numpy.typing import NDArray
    from sqlalchemy.orm import Session

# 光谱分段（紫外/可见/近红外/长波），长波段走配置
_UV_BAND = (300.0, 400.0)
_VISIBLE_BAND = (400.0, 700.0)
_NIR_BAND = (700.0, 2500.0)

# 光学算法名（与前端展示/验证报告降级判定兼容）
_ALGO_TMM = "tmm"
_ALGO_INCOHERENT = "incoherent"


def _pick(db: Session, key: str, cfg_value: Any, default: Any) -> Any:
    """配置取值优先级：请求显式值 > app_config 覆盖 > 代码默认值。"""
    if cfg_value is not None:
        return cfg_value
    stored = get_config(db, key)
    return default if stored is None else stored


def resolve_calculation_config(
    db: Session, config_in: CalculationConfigIn
) -> dict[str, Any]:
    """解析计算配置（T2.10 配置合并）。"""
    lw_band = _pick(db, CFG_KEY_LW_BAND, None, [DEFAULT_LW_BAND_MIN_NM, DEFAULT_LW_BAND_MAX_NM])
    lw_min, lw_max = DEFAULT_LW_BAND_MIN_NM, DEFAULT_LW_BAND_MAX_NM
    if isinstance(lw_band, (list, tuple)) and len(lw_band) >= 2:
        lw_min, lw_max = float(lw_band[0]), float(lw_band[1])
    cfg: dict[str, Any] = {
        "wavelength_min_nm": float(
            _pick(
                db, CFG_KEY_WAVELENGTH_MIN,
                config_in.wavelength_min_nm, DEFAULT_WAVELENGTH_MIN_NM,
            )
        ),
        "wavelength_max_nm": float(
            _pick(
                db, CFG_KEY_WAVELENGTH_MAX,
                config_in.wavelength_max_nm, DEFAULT_WAVELENGTH_MAX_NM,
            )
        ),
        "sample_points": int(
            _pick(db, CFG_KEY_SAMPLE_POINTS, config_in.sample_points, DEFAULT_SAMPLE_POINTS)
        ),
        "grid_type": str(_pick(db, CFG_KEY_GRID_TYPE, config_in.grid_type, DEFAULT_GRID_TYPE)),
        "angle_incidence_deg": float(
            _pick(
                db, CFG_KEY_ANGLE_INCIDENCE,
                config_in.angle_incidence_deg, DEFAULT_ANGLE_INCIDENCE_DEG,
            )
        ),
        "polarization": str(_pick(db, CFG_KEY_POLARIZATION, config_in.polarization, "s")),
        "lw_band_min_nm": float(
            lw_min if config_in.lw_band_min_nm is None else config_in.lw_band_min_nm
        ),
        "lw_band_max_nm": float(
            lw_max if config_in.lw_band_max_nm is None else config_in.lw_band_max_nm
        ),
        "blackbody_temp_k": float(
            _pick(db, CFG_KEY_BLACKBODY_TEMP, config_in.blackbody_temp_k, DEFAULT_BLACKBODY_TEMP_K)
        ),
        "energy_tol": float(
            _pick(db, CFG_KEY_ENERGY_TOL, config_in.energy_tol, DEFAULT_ENERGY_TOL)
        ),
        "n_out": float(
            _pick(db, CFG_KEY_EXIT_MEDIUM_INDEX, config_in.n_out, DEFAULT_EXIT_MEDIUM_INDEX)
        ),
    }
    if cfg["wavelength_min_nm"] >= cfg["wavelength_max_nm"]:
        raise AppError(VALIDATION_ERROR, "波长范围非法：需要 min < max", {})
    if cfg["lw_band_min_nm"] >= cfg["lw_band_max_nm"]:
        raise AppError(VALIDATION_ERROR, "长波波段非法：需要 min < max", {})
    return cfg


def _validate_layers(db: Session, layers: list[Any]) -> list[Any]:
    """T2.11 层结构校验：层数、厚度、材料存在、光学数据可用。"""
    if not 1 <= len(layers) <= MAX_LAYERS:
        raise AppError(VALIDATION_ERROR, f"层数必须在 1~{MAX_LAYERS} 之间", {"count": len(layers)})
    materials = []
    for layer in layers:
        if layer.thickness <= 0:
            raise AppError(VALIDATION_ERROR, "各层厚度必须为正", {"material_id": layer.material_id})
        material = get_or_404(db, layer.material_id)  # 材料不存在 → 404
        optical = get_optical(db, layer.material_id)
        if len(optical) < 2:
            raise AppError(
                OPTICAL_DATA_INSUFFICIENT,
                f"材料「{material.name}」缺少光学常数数据（至少 2 个波长点）",
                {"material_id": layer.material_id},
            )
        materials.append((material, optical))
    return materials


def _material_coverage(optical: list[Any]) -> tuple[float, float]:
    """材料光学数据的波长覆盖区间（最小/最大数据波长，单位 nm）。"""
    wls = [float(o.wavelength_nm) for o in optical]
    return min(wls), max(wls)


def resolve_data_coverage(
    layer_materials: list[Any],
) -> tuple[float, float, list[str]]:
    """识别所有层材料的数据覆盖边界（取各层覆盖区间的交集）。

    返回 (cover_min, cover_max, limiting_materials)：
    - cover_min = 所有层数据最小波长的最大值；
    - cover_max = 所有层数据最大波长的最小值；
    - limiting_materials 为导致范围收窄的材料名（用于用户提示）。
    交集为空时 cover_min > cover_max（由调用方按超出范围处理）。
    """
    ranges = [(material.name, *_material_coverage(optical)) for material, optical in layer_materials]
    cover_min = max(r[1] for r in ranges)
    cover_max = min(r[2] for r in ranges)
    limiting = [r[0] for r in ranges if r[1] == cover_min or r[2] == cover_max]
    return cover_min, cover_max, limiting


def _validate_wavelength_coverage(
    cfg: dict[str, Any], cover_min: float, cover_max: float, limiting: list[str]
) -> None:
    """波长范围必须完全落在数据覆盖区间内（仅实测数据，不做外推）。

    超出时返回 WAVELENGTH_OUT_OF_RANGE，detail 携带可计算范围供前端提示。
    """
    req_min, req_max = cfg["wavelength_min_nm"], cfg["wavelength_max_nm"]
    if req_min < cover_min or req_max > cover_max:
        raise AppError(
            WAVELENGTH_OUT_OF_RANGE,
            (
                f"波长范围 {req_min:.0f}–{req_max:.0f} nm 超出所选材料的数据覆盖范围，"
                f"当前可计算范围为 {cover_min:.0f}–{cover_max:.0f} nm"
            ),
            {
                "min_nm": cover_min,
                "max_nm": cover_max,
                "request_min_nm": req_min,
                "request_max_nm": req_max,
                "limiting_materials": limiting,
            },
        )


def _load_layer_nk(
    optical: list[Any], grid: NDArray[np.float64]
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """材料光学数据在目标网格上插值（n 对数-对数、k 线性）。

    网格已由数据覆盖校验保证落在实测范围内，不发生端点外推。
    """
    wl_data = np.array([o.wavelength_nm for o in optical], dtype=np.float64)
    n_data = np.array([o.n for o in optical], dtype=np.float64)
    k_data = np.array([o.k for o in optical], dtype=np.float64)
    return interpolate_nk(grid, wl_data, n_data, k_data)


def _compute_wavelength(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    cfg: dict[str, Any],
) -> tuple[float, float, float, str, tuple[int, ...]]:
    """单波长光学计算：单程透过率阈值策略（内嵌 TMM 参考库 inc_tmm）。

    返回 (R, T, A, 算法名, 非相干层索引)：
    - 算法名 "tmm"（全相干）或 "incoherent"（存在非相干层）；
    - 计算不稳定（自检失败重算后仍不达标）时抛出业务错误。
    """
    try:
        return optical_compute(
            n_list,
            thickness_nm,
            wavelength_nm,
            n_out=cfg["n_out"],
            angle_deg=cfg["angle_incidence_deg"],
            polarization=cfg["polarization"],
            energy_tol=cfg["energy_tol"],
        )
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            CALCULATION_FAILED,
            f"波长 {wavelength_nm:.0f} nm 光学计算失败：{exc}",
            {"wavelength_nm": wavelength_nm},
        ) from exc


def _merge_events(
    events: list[tuple[int, str, str]], grid: NDArray[np.float64]
) -> list[DegradedEvent]:
    """将连续波长上的降级事件按区间合并。"""
    if not events:
        return []
    merged: list[DegradedEvent] = []
    start_idx, algo, reason = events[0]
    prev_idx = start_idx
    for idx, cur_algo, cur_reason in events[1:]:
        if cur_algo == algo and cur_reason == reason and idx == prev_idx + 1:
            prev_idx = idx
            continue
        merged.append(
            DegradedEvent(
                algorithm=algo,
                reason=reason,
                wavelength_min_nm=float(grid[start_idx]),
                wavelength_max_nm=float(grid[prev_idx]),
            )
        )
        start_idx, algo, reason = idx, cur_algo, cur_reason
        prev_idx = idx
    merged.append(
        DegradedEvent(
            algorithm=algo,
            reason=reason,
            wavelength_min_nm=float(grid[start_idx]),
            wavelength_max_nm=float(grid[prev_idx]),
        )
    )
    return merged


def _band_mean(
    wl: NDArray[np.float64], values: NDArray[np.float64], lo: float, hi: float
) -> float | None:
    """段内平均透过率；段内采样点少于 2 个时视为波段未覆盖，返回 None。"""
    mask = (wl >= lo) & (wl <= hi)
    if int(mask.sum()) < 2:
        return None
    return float(np.mean(values[mask]))


def validate_calculation_request(db: Session, request: CalculationRequest) -> None:
    """T2.12 校验接口调用：校验配置、层结构与数据覆盖，不执行计算。"""
    cfg = resolve_calculation_config(db, request.config)
    layer_materials = _validate_layers(db, request.layers)
    cover_min, cover_max, limiting = resolve_data_coverage(layer_materials)
    _validate_wavelength_coverage(cfg, cover_min, cover_max, limiting)


def calculate(db: Session, request: CalculationRequest) -> CalculationResult:
    """执行完整性能计算（T2.10 编排）。"""
    cfg = resolve_calculation_config(db, request.config)
    layer_materials = _validate_layers(db, request.layers)
    # 波长覆盖校验：仅使用实测数据，超出可计算范围直接报错（不再外推）
    cover_min, cover_max, limiting = resolve_data_coverage(layer_materials)
    _validate_wavelength_coverage(cfg, cover_min, cover_max, limiting)

    # ---- 热性能混合 ----------------------------------------------------------
    thermal_inputs = [
        ThermalInput(
            thickness_um=thickness_to_um(layer.thickness, layer.unit),
            density=material.density,
            thermal_conductivity=material.thermal_conductivity,
            specific_heat=material.specific_heat,
        )
        for (layer, (material, _optical)) in zip(request.layers, layer_materials, strict=True)
    ]
    thermal_raw = compute_thermal(thermal_inputs)
    layer_details = []
    for layer, (material, _optical) in zip(request.layers, layer_materials, strict=True):
        thickness_um = thickness_to_um(layer.thickness, layer.unit)
        entry = next(
            (
                d
                for d in thermal_raw.layer_details
                if d["thickness_um"] == thickness_um
            ),
            {},
        )
        layer_details.append(
            {
                "material_id": material.id,
                "name": material.name,
                "thickness_um": thickness_um,
                "density": entry.get("density"),
                "thermal_conductivity": entry.get("thermal_conductivity"),
                "specific_heat": entry.get("specific_heat"),
            }
        )
    thermal = ThermalResultOut(
        total_thickness_um=thermal_raw.total_thickness_um,
        density=thermal_raw.density,
        specific_heat=thermal_raw.specific_heat,
        thermal_conductivity=thermal_raw.thermal_conductivity,
        coverage=thermal_raw.coverage,
        layer_details=layer_details,
    )

    # ---- 光学管线 -------------------------------------------------------------
    grid = make_wavelength_grid(
        cfg["wavelength_min_nm"],
        cfg["wavelength_max_nm"],
        cfg["sample_points"],
        cfg["grid_type"],
    )
    layer_nk: list[tuple[NDArray[np.float64], NDArray[np.float64]]] = []
    for (_layer, (_material, optical)) in zip(request.layers, layer_materials, strict=True):
        n, k = _load_layer_nk(optical, grid)
        layer_nk.append((n, k))

    thickness_nm = [
        thickness_to_um(layer.thickness, layer.unit) * 1000.0
        for layer in request.layers
    ]
    r_vals: list[float] = []
    t_vals: list[float] = []
    a_vals: list[float] = []
    degrade_events: list[tuple[int, str, str]] = []
    for i, wavelength in enumerate(grid):
        n_list = [complex(n[i], k[i]) for (n, k) in layer_nk]
        r, t, a, algo, inc_indices = _compute_wavelength(
            n_list, thickness_nm, float(wavelength), cfg
        )
        r_vals.append(r)
        t_vals.append(t)
        a_vals.append(a)
        if algo != _ALGO_TMM:
            reason = (
                f"层 {inc_indices} 按非相干处理"
                f"（单程透过率低于阈值 {COHERENCY_THRESHOLD} 或厚膜去相干）"
            )
            degrade_events.append((i, algo, reason))

    wl_array = np.asarray(grid, dtype=np.float64)
    t_array = np.asarray(t_vals, dtype=np.float64)
    a_array = np.asarray(a_vals, dtype=np.float64)
    events = _merge_events(degrade_events, grid)

    # ---- 长波发射率（基尔霍夫）------------------------------------------------
    # 波长网格未覆盖长波波段时置 None，并记录 missing_band 降级事件。
    longwave: LongwaveResult | None = None
    try:
        eps, alpha = emissivity(
            wl_array,
            a_array,
            cfg["blackbody_temp_k"],
            cfg["lw_band_min_nm"],
            cfg["lw_band_max_nm"],
        )
        longwave = LongwaveResult(
            emissivity=eps,
            absorptivity=alpha,
            band_min_nm=cfg["lw_band_min_nm"],
            band_max_nm=cfg["lw_band_max_nm"],
            blackbody_temp_k=cfg["blackbody_temp_k"],
        )
    except ValueError:
        events.append(
            DegradedEvent(
                algorithm="missing_band",
                reason=(
                    f"长波波段 {cfg['lw_band_min_nm']:.0f}~{cfg['lw_band_max_nm']:.0f} nm "
                    "内采样点不足，发射率计算跳过"
                ),
                wavelength_min_nm=cfg["lw_band_min_nm"],
                wavelength_max_nm=cfg["lw_band_max_nm"],
            )
        )

    # ---- PAR 指标（McCree 加权）------------------------------------------------
    # 波长网格未覆盖 PAR 段时置 None，并记录 missing_band 降级事件。
    par: ParResult | None = None
    try:
        t_par, t_par_w = par_weighted_transmittance(wl_array, t_array)
        par = ParResult(t_par=t_par, t_par_w=t_par_w)
    except ValueError:
        events.append(
            DegradedEvent(
                algorithm="missing_band",
                reason=(
                    f"PAR 段 {PAR_MIN_NM:.0f}~{PAR_MAX_NM:.0f} nm 内采样点不足，"
                    "PAR 指标计算跳过"
                ),
                wavelength_min_nm=PAR_MIN_NM,
                wavelength_max_nm=PAR_MAX_NM,
            )
        )

    summary = SpectralSummary(
        uv_mean_t=_band_mean(wl_array, t_array, *_UV_BAND),
        visible_mean_t=_band_mean(wl_array, t_array, *_VISIBLE_BAND),
        nir_mean_t=_band_mean(wl_array, t_array, *_NIR_BAND),
        longwave_mean_t=_band_mean(wl_array, t_array, cfg["lw_band_min_nm"], cfg["lw_band_max_nm"]),
    )
    degraded = DegradedInfo(triggered=bool(events), events=events)

    return CalculationResult(
        thermal=thermal,
        optical=OpticalSpectrum(
            wavelengths_nm=[float(x) for x in grid],
            transmittance=t_vals,
            reflectance=r_vals,
            absorptance=a_vals,
        ),
        longwave=longwave,
        par=par,
        spectral_summary=summary,
        degraded=degraded,
    )
