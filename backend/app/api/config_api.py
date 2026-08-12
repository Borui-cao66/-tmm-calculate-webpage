"""设置 API（M6 密钥；M8 默认计算参数与匹配权重）。

默认计算参数读写 app_config 表，输出为合并代码默认值后的完整配置；
匹配权重以 JSON 数组 `[光谱权重, 环境权重]` 存储（详细设计 §4.7）。
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import config as app_config
from app import schemas
from app.database import get_db
from app.errors import VALIDATION_ERROR, AppError
from app.services import ai_service, matching_service
from app.services.config_service import get_config, set_config

router = APIRouter(prefix="/api/config", tags=["设置"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/api_key", response_model=schemas.ApiKeyStatusOut)
def read_api_key(db: DbSession) -> schemas.ApiKeyStatusOut:
    """读取密钥状态（仅掩码 + 是否已配置）。"""
    status = ai_service.api_key_status(db)
    return schemas.ApiKeyStatusOut(
        configured=bool(status["configured"]), mask=str(status["mask"])
    )


@router.put("/api_key", response_model=schemas.ApiKeyStatusOut)
def save_api_key(
    db: DbSession, payload: schemas.ApiKeyIn
) -> schemas.ApiKeyStatusOut:
    """保存/更新密钥（Fernet 加密落库，不回显明文）。"""
    ai_service.set_api_key(db, payload.api_key)
    status = ai_service.api_key_status(db)
    return schemas.ApiKeyStatusOut(
        configured=bool(status["configured"]), mask=str(status["mask"])
    )


def _pick(db: Session, key: str, default: Any) -> Any:
    """读取 app_config 覆盖值；未配置返回代码默认值。"""
    stored = get_config(db, key)
    return default if stored is None else stored


def _calc_defaults(db: Session) -> dict[str, Any]:
    """合并 app_config 与代码默认值，返回完整默认计算参数。"""
    lw_band = _pick(db, app_config.CFG_KEY_LW_BAND, None)
    lw_min = app_config.DEFAULT_LW_BAND_MIN_NM
    lw_max = app_config.DEFAULT_LW_BAND_MAX_NM
    if isinstance(lw_band, (list, tuple)) and len(lw_band) >= 2:
        lw_min, lw_max = float(lw_band[0]), float(lw_band[1])
    cfg: dict[str, Any] = {
        "wavelength_min_nm": float(
            _pick(db, app_config.CFG_KEY_WAVELENGTH_MIN, app_config.DEFAULT_WAVELENGTH_MIN_NM)
        ),
        "wavelength_max_nm": float(
            _pick(db, app_config.CFG_KEY_WAVELENGTH_MAX, app_config.DEFAULT_WAVELENGTH_MAX_NM)
        ),
        "sample_points": int(
            _pick(db, app_config.CFG_KEY_SAMPLE_POINTS, app_config.DEFAULT_SAMPLE_POINTS)
        ),
        "grid_type": str(_pick(db, app_config.CFG_KEY_GRID_TYPE, app_config.DEFAULT_GRID_TYPE)),
        "angle_incidence_deg": float(
            _pick(db, app_config.CFG_KEY_ANGLE_INCIDENCE, app_config.DEFAULT_ANGLE_INCIDENCE_DEG)
        ),
        "polarization": str(_pick(db, app_config.CFG_KEY_POLARIZATION, "s")),
        "lw_band_min_nm": lw_min,
        "lw_band_max_nm": lw_max,
        "blackbody_temp_k": float(
            _pick(db, app_config.CFG_KEY_BLACKBODY_TEMP, app_config.DEFAULT_BLACKBODY_TEMP_K)
        ),
        "energy_tol": float(
            _pick(db, app_config.CFG_KEY_ENERGY_TOL, app_config.DEFAULT_ENERGY_TOL)
        ),
        "n_out": float(
            _pick(db, app_config.CFG_KEY_EXIT_MEDIUM_INDEX, app_config.DEFAULT_EXIT_MEDIUM_INDEX)
        ),
    }
    if cfg["wavelength_min_nm"] >= cfg["wavelength_max_nm"]:
        raise AppError(VALIDATION_ERROR, "波长范围非法：需要 min < max", {})
    return cfg


@router.get("/defaults", response_model=schemas.CalcDefaultsOut)
def read_calc_defaults(db: DbSession) -> schemas.CalcDefaultsOut:
    """读取默认计算参数（合并 app_config 与代码默认值）。"""
    return schemas.CalcDefaultsOut(**_calc_defaults(db))


@router.put("/defaults", response_model=schemas.CalcDefaultsOut)
def save_calc_defaults(
    db: DbSession, payload: schemas.CalcDefaultsIn
) -> schemas.CalcDefaultsOut:
    """保存默认计算参数（仅覆盖提供的字段，其余保留）。"""
    data = payload.model_dump(exclude_none=True)
    mapping: list[tuple[str, str]] = [
        ("wavelength_min_nm", app_config.CFG_KEY_WAVELENGTH_MIN),
        ("wavelength_max_nm", app_config.CFG_KEY_WAVELENGTH_MAX),
        ("sample_points", app_config.CFG_KEY_SAMPLE_POINTS),
        ("grid_type", app_config.CFG_KEY_GRID_TYPE),
        ("angle_incidence_deg", app_config.CFG_KEY_ANGLE_INCIDENCE),
        ("blackbody_temp_k", app_config.CFG_KEY_BLACKBODY_TEMP),
        ("energy_tol", app_config.CFG_KEY_ENERGY_TOL),
        ("n_out", app_config.CFG_KEY_EXIT_MEDIUM_INDEX),
    ]
    for field, cfg_key in mapping:
        if field in data:
            set_config(db, cfg_key, data[field])
    if "lw_band_min_nm" in data or "lw_band_max_nm" in data:
        current = _calc_defaults(db)
        lw_min = data.get("lw_band_min_nm", current["lw_band_min_nm"])
        lw_max = data.get("lw_band_max_nm", current["lw_band_max_nm"])
        if lw_min >= lw_max:
            raise AppError(VALIDATION_ERROR, "长波波段非法：需要 min < max", {})
        set_config(db, app_config.CFG_KEY_LW_BAND, [lw_min, lw_max])
    return schemas.CalcDefaultsOut(**_calc_defaults(db))


@router.get("/match_weights", response_model=schemas.MatchWeightsOut)
def read_match_weights(db: DbSession) -> schemas.MatchWeightsOut:
    """读取作物匹配权重。"""
    spectral, env = matching_service.match_weights(db)
    return schemas.MatchWeightsOut(spectral=spectral, env=env)


@router.put("/match_weights", response_model=schemas.MatchWeightsOut)
def save_match_weights(
    db: DbSession, payload: schemas.MatchWeightsIn
) -> schemas.MatchWeightsOut:
    """保存作物匹配权重（光谱 + 环境 = 1，Pydantic 已校验）。"""
    set_config(db, app_config.CFG_KEY_MATCH_WEIGHTS, [payload.spectral, payload.env])
    return schemas.MatchWeightsOut(spectral=payload.spectral, env=payload.env)
