"""作物匹配服务（M5）：匹配权重配置读取与评分编排。

依赖：app.algorithms.matching_algo（纯算法）、app_config 表（权重配置）、
M2 计算服务（光谱/发射率输入）。
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from app.algorithms.matching_algo import (
    env_score,
    humidity_score,
    spectral_score_with_fallback,
    temp_score,
    total_score,
)
from app.config import (
    CFG_KEY_MATCH_WEIGHTS,
    DEFAULT_MATCH_WEIGHT_ENV,
    DEFAULT_MATCH_WEIGHT_SPECTRAL,
)
from app.errors import RECORD_NOT_FOUND, VALIDATION_ERROR, AppError
from app.models import CalculationRecord, Crop, RecordLayer
from app.schemas import (
    CalculationConfigIn,
    CalculationRequest,
    CropMatchOut,
    LayerIn,
    MatchRequest,
    MatchResponse,
    MatchWeightsOut,
)
from app.services import config_service
from app.services.calculation_service import calculate
from app.services.crop_service import get_spectrum

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def match_weights(db: Session) -> tuple[float, float]:
    """读取匹配权重（光谱、环境），无效或缺省回退默认 0.5/0.5。

    配置存储为 JSON 数组 `[光谱权重, 环境权重]`（app_config 键 match_weights，
    见 detailed-design.md §4.7）；读取后归一化保证权重和为 1。
    """
    default = (DEFAULT_MATCH_WEIGHT_SPECTRAL, DEFAULT_MATCH_WEIGHT_ENV)
    raw = config_service.get_config(db, CFG_KEY_MATCH_WEIGHTS, None)
    if not isinstance(raw, list) or len(raw) != 2:
        return default
    try:
        w_spec, w_env = float(raw[0]), float(raw[1])
    except (TypeError, ValueError):
        return default
    if not (math.isfinite(w_spec) and math.isfinite(w_env)):
        return default
    if w_spec < 0.0 or w_env < 0.0 or w_spec + w_env <= 0.0:
        return default
    total = w_spec + w_env
    return w_spec / total, w_env / total


def _calculation_request(
    db: Session, request: MatchRequest
) -> CalculationRequest:
    """解析匹配输入为计算请求（record_id → 重算；layers → 直接使用）。"""
    if request.record_id is not None:
        record = db.get(CalculationRecord, request.record_id)
        if record is None:
            raise AppError(
                RECORD_NOT_FOUND, "计算记录不存在", {"record_id": request.record_id}
            )
        layers = (
            db.query(RecordLayer)
            .filter(RecordLayer.record_id == record.id)
            .order_by(RecordLayer.layer_index)
            .all()
        )
        if not layers:
            raise AppError(
                VALIDATION_ERROR, "记录缺少层结构，无法重算光谱", {"record_id": record.id}
            )
        config = CalculationConfigIn.model_validate(record.config or {})
        return CalculationRequest(
            layers=[
                LayerIn(material_id=layer.material_id, thickness=layer.thickness, unit=layer.unit)
                for layer in layers
            ],
            config=config,
        )
    assert request.layers is not None  # MatchRequest 校验保证二选一
    return CalculationRequest(layers=request.layers, config=request.config)


def _evaluate_crop(
    db: Session,
    crop: Crop,
    wl: np.ndarray,
    transmittance: np.ndarray,
    emissivity: float | None,
    t_par: float | None,
    *,
    w_spec: float,
    w_env: float,
    ambient_temp: float,
    ambient_humidity: float | None,
) -> CropMatchOut:
    """对单个作物评分（光谱+环境+综合，含三级兜底）。"""
    points = get_spectrum(db, crop.id)
    demand = [(p.wavelength_nm, p.weight) for p in points] or None
    spec, spec_ev = spectral_score_with_fallback(
        wl,
        transmittance,
        demand,
        light_preference=crop.light_preference,
        t_par=t_par,
    )
    temp, temp_ev = temp_score(
        emissivity,
        crop.opt_temp_min,
        crop.opt_temp_max,
        ambient_temp=ambient_temp,
    )
    hum, hum_ev = humidity_score(
        crop.humidity_min,
        crop.humidity_max,
        ambient_humidity=ambient_humidity,
    )
    env, env_ev = env_score((temp, temp_ev), (hum, hum_ev))
    total = total_score((spec, spec_ev), (env, env_ev), w_spec, w_env)
    evaluated: list[str] = []
    if spec_ev:
        evaluated.append("光谱")
    if temp_ev:
        evaluated.append("温度")
    if hum_ev:
        evaluated.append("湿度")
    return CropMatchOut(
        crop_id=crop.id,
        name=crop.name,
        spectral_score=spec if spec_ev else None,
        temperature_score=temp if temp_ev else None,
        humidity_score=hum if hum_ev else None,
        env_score=env if env_ev else None,
        total_score=total,
        evaluated=evaluated,
    )


def match_crops(db: Session, request: MatchRequest) -> MatchResponse:
    """执行作物匹配：计算光谱 → 逐作物评分 → 按综合分降序。

    完全无参数（光谱与环境均未评估）的作物 total_score 为 None，排在末尾，
    不参与正常排序（"数据不足，无法评估"）。
    """
    calc_request = _calculation_request(db, request)
    result = calculate(db, calc_request)

    wl = np.asarray(result.optical.wavelengths_nm, dtype=np.float64)
    t = np.asarray(result.optical.transmittance, dtype=np.float64)
    emissivity = result.longwave.emissivity if result.longwave else None
    t_par = result.par.t_par if result.par else None

    w_spec, w_env = match_weights(db)
    crops = db.query(Crop).order_by(Crop.name).all()
    outcomes = [
        _evaluate_crop(
            db,
            crop,
            wl,
            t,
            emissivity,
            t_par,
            w_spec=w_spec,
            w_env=w_env,
            ambient_temp=float(request.ambient_temp_c or 10.0),
            ambient_humidity=request.ambient_humidity_pct,
        )
        for crop in crops
    ]
    outcomes.sort(
        key=lambda out: (out.total_score is None, -(out.total_score or 0.0))
    )
    return MatchResponse(
        weights=MatchWeightsOut(spectral=w_spec, env=w_env),
        results=outcomes,
    )
