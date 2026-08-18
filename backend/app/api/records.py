"""记录与历史对比 API（M4）。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

import matplotlib.pyplot as plt
from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app import schemas
from app.charts.i18n import tr
from app.charts.storage import save_chart
from app.database import get_db
from app.errors import VALIDATION_ERROR, AppError
from app.models import RecordLayer
from app.services import calculation_service, chart_service, record_service

if TYPE_CHECKING:
    from app.models import CalculationRecord

router = APIRouter(prefix="/api/records", tags=["记录"])

DbSession = Annotated[Session, Depends(get_db)]


def _build_tra_charts(
    db: Session,
    records: list[CalculationRecord],
    language: str,
) -> list[schemas.ChartFileOut]:
    """按 config+layers 重算各记录全光谱，生成 TRA 光谱对比图。

    任一记录重算失败（材料被删/波长覆盖变化等）时跳过该记录；
    成功方案数 <2 时返回空列表（前端不显示 TRA 对比区块）。
    """
    schemes: list[dict[str, Any]] = []
    for record in records:
        try:
            layers_rows = (
                db.query(RecordLayer)
                .filter(RecordLayer.record_id == record.id)
                .order_by(RecordLayer.layer_index)
                .all()
            )
            request = schemas.CalculationRequest(
                layers=[
                    schemas.LayerIn(
                        material_id=layer.material_id,
                        thickness=layer.thickness,
                        unit=layer.unit,
                    )
                    for layer in layers_rows
                ],
                config=schemas.CalculationConfigIn(
                    **((record.config or {}) if isinstance(record.config, dict) else {})
                ),
            )
            result = calculation_service.calculate(db, request)
        except Exception:
            continue
        optical = result.optical
        schemes.append(
            {
                "name": record.name,
                "wavelengths_nm": optical.wavelengths_nm,
                "transmittance": optical.transmittance,
                "reflectance": optical.reflectance,
                "absorptance": optical.absorptance,
            }
        )
    if len(schemes) < 2:
        return []
    fig = chart_service.render_tra_comparison_chart(schemes, lang=language)
    try:
        return save_chart(fig, "tra_comparison", bbox_tight=True)
    finally:
        plt.close(fig)


@router.post("", response_model=schemas.RecordOut, status_code=201)
def create_record(db: DbSession, payload: schemas.RecordSaveIn) -> schemas.RecordOut:
    """保存计算案例（全光谱不落库，仅存汇总指标）。"""
    record = record_service.save_record(db, payload)
    return record_service.to_out(db, record)


@router.get("", response_model=list[schemas.RecordSummaryOut])
def list_records(
    db: DbSession,
    keyword: str | None = None,
) -> list[schemas.RecordSummaryOut]:
    """记录列表（含公共指标摘要），支持按名称关键字过滤。"""
    records = record_service.list_records(db, keyword)
    return [record_service.to_summary(record) for record in records]


@router.get("/{record_id}", response_model=schemas.RecordOut)
def get_record(db: DbSession, record_id: str) -> schemas.RecordOut:
    """记录详情（含层结构；可据 config+layers 重算全光谱）。"""
    return record_service.to_out(db, record_service.get_or_404(db, record_id))


@router.put("/{record_id}", response_model=schemas.RecordOut)
def rename_record(
    db: DbSession,
    record_id: str,
    payload: schemas.RecordRenameIn,
) -> schemas.RecordOut:
    """重命名记录。"""
    record = record_service.rename_record(db, record_id, payload.name)
    return record_service.to_out(db, record)


@router.delete("/{record_id}", status_code=204)
def delete_record(db: DbSession, record_id: str) -> None:
    """删除记录，同时清理本记录关联的图表文件。"""
    record_service.delete_record(db, record_id)


@router.post("/compare/pair", response_model=schemas.PairCompareOut)
def compare_pair(
    db: DbSession,
    ids: Annotated[list[str], Body(min_length=2, max_length=2)],
    language: Annotated[str, Query(pattern="^(zh|en)$")] = "zh",
) -> schemas.PairCompareOut:
    """两两对比：并排表格（差异值/差异百分比）+ M3 对比图。"""
    r1 = record_service.get_or_404(db, ids[0])
    r2 = record_service.get_or_404(db, ids[1])
    m1 = record_service.extract_metrics(r1)
    m2 = record_service.extract_metrics(r2)

    rows: list[schemas.PairCompareRow] = []
    chart_metrics: dict[str, list[float]] = {}
    for key in record_service.METRIC_KEYS:
        v1 = m1[key]
        v2 = m2[key]
        diff: float | None = None
        diff_pct: float | None = None
        if v1 is not None and v2 is not None:
            diff = v2 - v1
            # 基数过小（<0.001，比例类指标）时百分比无工程意义，返回 null 由前端显示"—"
            if abs(v1) >= 1e-3:
                diff_pct = diff / v1 * 100.0
            chart_metrics[key] = [v1, v2]
        rows.append(
            schemas.PairCompareRow(
                key=key,
                label=tr(language, key),
                value1=v1,
                value2=v2,
                diff=diff,
                diff_pct=diff_pct,
            )
        )

    charts: list[schemas.ChartFileOut] = []
    if chart_metrics:
        fig = chart_service.render_comparison_chart(
            [r1.name, r2.name], chart_metrics, lang=language
        )
        try:
            charts = save_chart(fig, "comparison")
        finally:
            plt.close(fig)
    tra_charts = _build_tra_charts(db, [r1, r2], language)
    return schemas.PairCompareOut(
        record1=record_service.to_summary(r1),
        record2=record_service.to_summary(r2),
        rows=rows,
        charts=charts,
        tra_charts=tra_charts,
    )


@router.post("/compare/multi", response_model=schemas.MultiCompareOut)
def compare_multi(
    db: DbSession,
    ids: Annotated[list[str] | None, Body()] = None,
    sort_by: Annotated[str | None, Query()] = None,
    language: Annotated[str, Query(pattern="^(zh|en)$")] = "zh",
) -> schemas.MultiCompareOut:
    """多记录汇总对比：指标矩阵（行=记录、列=指标）+ 汇总对比图。

    body 为空数组/缺省表示全部记录；sort_by 支持按任一数值指标降序。
    """
    records = record_service.list_records_by_ids(db, ids)
    summaries = [record_service.to_summary(record) for record in records]
    if sort_by is not None:
        if sort_by not in record_service.METRIC_KEYS:
            raise AppError(
                VALIDATION_ERROR,
                f"不支持的排序指标：{sort_by}",
                {"valid_keys": list(record_service.METRIC_KEYS)},
            )
        summaries.sort(
            key=lambda s: (
                s.summary.get(sort_by) is None,
                -(s.summary.get(sort_by) or 0.0),
            )
        )

    charts: list[schemas.ChartFileOut] = []
    if len(summaries) >= 2:
        chart_metrics: dict[str, list[float]] = {}
        for key in record_service.METRIC_KEYS:
            collected: list[float] = []
            for summary in summaries:
                value = summary.summary.get(key)
                if value is None:
                    break
                collected.append(value)
            else:
                chart_metrics[key] = collected
        if chart_metrics:
            fig = chart_service.render_comparison_chart(
                [summary.name for summary in summaries],
                chart_metrics,
                lang=language,
            )
            try:
                charts = save_chart(fig, "comparison")
            finally:
                plt.close(fig)
    tra_charts = _build_tra_charts(db, records, language)
    return schemas.MultiCompareOut(
        sort_by=sort_by,
        records=summaries,
        charts=charts,
        tra_charts=tra_charts,
    )
