"""记录服务（M4）：案例保存、管理、对比指标提取。

全光谱数组不落库，仅存汇总指标（详细设计 §4.6）；层结构存
record_layers，可据 config+layers 重算全光谱。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import uuid4

from app.charts.storage import STATIC_URL_PREFIX
from app.config import CHARTS_DIR
from app.errors import RECORD_NOT_FOUND, VALIDATION_ERROR, AppError
from app.models import CalculationRecord, Material, RecordLayer
from app.schemas import (
    DegradedInfo,
    LongwaveResult,
    ParResult,
    RecordLayerOut,
    RecordOut,
    RecordSaveIn,
    RecordSummaryOut,
    SpectralSummary,
    ThermalResultOut,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def save_record(db: Session, data: RecordSaveIn) -> CalculationRecord:
    """保存计算案例（records + record_layers，事务）。

    引用不存在的材料时抛 VALIDATION_ERROR；其余校验由 Pydantic 完成。
    """
    missing = [
        layer.material_id
        for layer in data.layers
        if db.get(Material, layer.material_id) is None
    ]
    if missing:
        raise AppError(
            VALIDATION_ERROR,
            "层引用的材料不存在",
            {"material_ids": missing},
        )
    record_id = uuid4().hex
    record = CalculationRecord(
        id=record_id,
        name=data.name,
        config=data.config.model_dump(exclude_none=True),
        thermal_results=data.thermal.model_dump(),
        optical_summary={
            "longwave": data.longwave.model_dump() if data.longwave else None,
            "par": data.par.model_dump() if data.par else None,
            "spectral_summary": data.spectral_summary.model_dump(),
        },
        match_scores=data.match_scores,
        ai_analysis=data.ai_analysis,
        degraded=data.degraded.model_dump(),
        charts=data.charts,
    )
    db.add(record)
    db.add_all(
        RecordLayer(
            record_id=record_id,
            layer_index=index,
            material_id=layer.material_id,
            thickness=layer.thickness,
            unit=layer.unit,
        )
        for index, layer in enumerate(data.layers)
    )
    db.commit()
    db.refresh(record)
    return record


def get_or_404(db: Session, record_id: str) -> CalculationRecord:
    """按 id 取记录，不存在抛 RECORD_NOT_FOUND。"""
    record = db.get(CalculationRecord, record_id)
    if record is None:
        raise AppError(
            RECORD_NOT_FOUND, "计算记录不存在", {"record_id": record_id}
        )
    return record


def get_layers(db: Session, record_id: str) -> list[RecordLayerOut]:
    """按序返回记录层结构（含材料名）。"""
    layers = (
        db.query(RecordLayer)
        .filter(RecordLayer.record_id == record_id)
        .order_by(RecordLayer.layer_index)
        .all()
    )
    out: list[RecordLayerOut] = []
    for layer in layers:
        material = db.get(Material, layer.material_id)
        out.append(
            RecordLayerOut(
                material_id=layer.material_id,
                material_name=material.name if material else layer.material_id,
                thickness=layer.thickness,
                unit=layer.unit,
            )
        )
    return out


def to_out(db: Session, record: CalculationRecord) -> RecordOut:
    """ORM 记录 → 详情输出模型（层结构含材料名）。"""
    optical: dict[str, Any] = record.optical_summary or {}
    return RecordOut(
        id=record.id,
        name=record.name,
        created_at=record.created_at,
        config=record.config or {},
        thermal=ThermalResultOut.model_validate(record.thermal_results),
        longwave=(
            LongwaveResult.model_validate(optical["longwave"])
            if optical.get("longwave")
            else None
        ),
        par=(
            ParResult.model_validate(optical["par"])
            if optical.get("par")
            else None
        ),
        spectral_summary=SpectralSummary.model_validate(
            optical.get("spectral_summary") or {}
        ),
        degraded=DegradedInfo.model_validate(record.degraded),
        match_scores=record.match_scores or {},
        layers=get_layers(db, record.id),
        ai_analysis=record.ai_analysis or [],
    )


def list_records(db: Session, keyword: str | None = None) -> list[CalculationRecord]:
    """记录列表：按关键字过滤名称，创建时间倒序。"""
    query = db.query(CalculationRecord)
    if keyword:
        query = query.filter(CalculationRecord.name.like(f"%{keyword}%"))
    return query.order_by(CalculationRecord.created_at.desc()).all()


def list_records_by_ids(
    db: Session, ids: list[str] | None = None
) -> list[CalculationRecord]:
    """按 id 列表取记录（保持顺序）；ids 为空/None 取全部。"""
    if not ids:
        return list_records(db)
    return [get_or_404(db, rid) for rid in ids]


def rename_record(db: Session, record_id: str, name: str) -> CalculationRecord:
    """重命名记录。"""
    record = get_or_404(db, record_id)
    record.name = name
    db.commit()
    db.refresh(record)
    return record


def delete_record(db: Session, record_id: str) -> None:
    """删除记录，同时清理本记录关联的图表文件与层结构。"""
    record = get_or_404(db, record_id)
    for entry in record.charts or []:
        _delete_chart_file(entry)
    db.query(RecordLayer).filter(RecordLayer.record_id == record_id).delete()
    db.delete(record)
    db.commit()


def _delete_chart_file(entry: Any) -> None:
    """删除 charts 清单中属于本应用静态目录的落盘文件（静默）。"""
    url = entry.get("url") if isinstance(entry, dict) else None
    if not isinstance(url, str) or not url.startswith(STATIC_URL_PREFIX):
        return
    filename = url.rsplit("/", 1)[-1]
    if not filename:
        return
    (CHARTS_DIR / filename).unlink(missing_ok=True)


# ---- 公共指标集（T4.3）--------------------------------------------------------

# 数值指标键（顺序即展示顺序；与图表 i18n 文案键一致，可直接用于 M3 对比图）
METRIC_KEYS = (
    "total_thickness",
    "density",
    "specific_heat",
    "thermal_conductivity",
    "emissivity_short",
    "absorptivity_short",
    "par_t",
    "par_t_w",
    "uv_t",
    "visible_t",
    "nir_t",
    "lw_t",
)


def extract_metrics(record: CalculationRecord) -> dict[str, float | None]:
    """提取统一公共指标集（数值缺失时为 None，与原始结果一致）。"""
    thermal: dict[str, Any] = record.thermal_results or {}
    optical: dict[str, Any] = record.optical_summary or {}
    longwave = optical.get("longwave") or {}
    par = optical.get("par") or {}
    spectral = optical.get("spectral_summary") or {}
    return {
        "total_thickness": thermal.get("total_thickness_um"),
        "density": thermal.get("density"),
        "specific_heat": thermal.get("specific_heat"),
        "thermal_conductivity": thermal.get("thermal_conductivity"),
        "emissivity_short": longwave.get("emissivity"),
        "absorptivity_short": longwave.get("absorptivity"),
        "par_t": par.get("t_par"),
        "par_t_w": par.get("t_par_w"),
        "uv_t": spectral.get("uv_mean_t"),
        "visible_t": spectral.get("visible_mean_t"),
        "nir_t": spectral.get("nir_mean_t"),
        "lw_t": spectral.get("longwave_mean_t"),
    }


def best_match(record: CalculationRecord) -> dict[str, float | str] | None:
    """提取最佳匹配作物与得分（match_scores.best 字段）。"""
    best = (record.match_scores or {}).get("best")
    if not isinstance(best, dict):
        return None
    crop = best.get("crop")
    score = best.get("score")
    if not isinstance(crop, str) or not isinstance(score, (int, float)):
        return None
    return {"crop": crop, "score": float(score)}


def to_summary(record: CalculationRecord) -> RecordSummaryOut:
    """记录 → 列表摘要（含公共指标集与最佳匹配）。"""
    return RecordSummaryOut(
        id=record.id,
        name=record.name,
        created_at=record.created_at,
        summary=extract_metrics(record),
        best_match=best_match(record),
    )
