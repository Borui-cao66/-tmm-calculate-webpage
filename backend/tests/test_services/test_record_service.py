"""记录服务测试（M4）：保存、管理、公共指标提取。"""

from __future__ import annotations

from app.models import CalculationRecord, Material
from app.schemas import RecordSaveIn
from app.services.record_service import (
    METRIC_KEYS,
    best_match,
    extract_metrics,
    get_or_404,
    save_record,
)
from app.services.seed_service import seed_default_data


def _payload(mid: str, name: str = "方案A") -> dict:
    return {
        "name": name,
        "layers": [
            {"material_id": mid, "thickness": 100.0, "unit": "μm"},
            {"material_id": mid, "thickness": 50.0, "unit": "μm"},
        ],
        "config": {"sample_points": 200},
        "thermal": {
            "total_thickness_um": 150.0,
            "density": 920.0,
            "specific_heat": 1900.0,
            "thermal_conductivity": 0.33,
            "coverage": {"PE": 1.0},
            "layer_details": [
                {"material_id": mid, "thickness_um": 100.0},
                {"material_id": mid, "thickness_um": 50.0},
            ],
        },
        "longwave": {
            "emissivity": 0.85,
            "absorptivity": 0.85,
            "band_min_nm": 8000.0,
            "band_max_nm": 14000.0,
            "blackbody_temp_k": 300.0,
        },
        "par": {"t_par": 0.86, "t_par_w": 0.84},
        "spectral_summary": {
            "uv_mean_t": 0.50,
            "visible_mean_t": 0.86,
            "nir_mean_t": 0.80,
            "longwave_mean_t": 0.12,
        },
        "degraded": {"triggered": False, "events": []},
        "match_scores": {"best": {"crop": "番茄", "score": 0.88}},
    }


def _save_with(db_session, name: str = "方案A") -> CalculationRecord:
    """预置种子材料后保存一条记录。"""
    seed_default_data(db_session)
    mid = db_session.query(Material).first().id
    return save_record(db_session, RecordSaveIn.model_validate(_payload(mid, name)))


def test_save_record_readback(db_session) -> None:
    """保存后可完整读回结构与汇总（T4.1 验收，service 层）。"""
    record = _save_with(db_session)
    assert record.id
    assert record.name == "方案A"
    optical = record.optical_summary
    assert optical["longwave"]["emissivity"] == 0.85
    assert optical["par"]["t_par"] == 0.86


def test_extract_metrics_full(db_session) -> None:
    """指标集字段完整（12 个数值键），数值与原始结果一致（T4.3 验收）。"""
    record = _save_with(db_session)
    metrics = extract_metrics(record)
    assert set(METRIC_KEYS) == set(metrics.keys())
    assert metrics["total_thickness"] == 150.0
    assert metrics["density"] == 920.0
    assert metrics["specific_heat"] == 1900.0
    assert metrics["thermal_conductivity"] == 0.33
    assert metrics["emissivity_short"] == 0.85
    assert metrics["absorptivity_short"] == 0.85
    assert metrics["par_t"] == 0.86
    assert metrics["par_t_w"] == 0.84
    assert metrics["uv_t"] == 0.50
    assert metrics["visible_t"] == 0.86
    assert metrics["nir_t"] == 0.80
    assert metrics["lw_t"] == 0.12


def test_extract_metrics_missing_optional() -> None:
    """longwave/par 缺失时对应指标为 None。"""
    record = CalculationRecord(
        id="r-empty",
        name="空结果",
        thermal_results={"total_thickness_um": 10.0},
        optical_summary={"spectral_summary": {}},
        degraded={"triggered": False, "events": []},
    )
    metrics = extract_metrics(record)
    assert metrics["total_thickness"] == 10.0
    assert metrics["density"] is None
    assert metrics["emissivity_short"] is None
    assert metrics["par_t"] is None
    assert metrics["uv_t"] is None


def test_best_match_extraction() -> None:
    """最佳匹配作物与得分提取。"""
    record = CalculationRecord(
        id="r-match",
        name="匹配",
        match_scores={"best": {"crop": "番茄", "score": 0.88}},
        degraded={"triggered": False, "events": []},
    )
    assert best_match(record) == {"crop": "番茄", "score": 0.88}
    record.match_scores = {}
    assert best_match(record) is None


def test_get_or_404(db_session) -> None:
    """不存在记录 → RECORD_NOT_FOUND 业务异常。"""
    from app.errors import RECORD_NOT_FOUND, AppError

    try:
        get_or_404(db_session, "no-such-id")
    except AppError as exc:
        assert exc.code == RECORD_NOT_FOUND
    else:
        raise AssertionError("应抛出 RECORD_NOT_FOUND")
