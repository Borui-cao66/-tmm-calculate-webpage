"""报告服务（M7/T7.1 编排 + T7.6 落盘 + T7.7 图表补生成）。

流程：按 record_id 取记录 → build_context 组装七部分数据 → 缺失图表
自动调用 M3 生成并内嵌（T7.7）→ 选择 PDF/Word 引擎渲染 → 落盘
data/reports/ → 返回下载信息。
"""

from __future__ import annotations

import base64
import logging
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import matplotlib.pyplot as plt

from app.charts.storage import save_chart
from app.config import CHARTS_DIR, REPORTS_DIR
from app.errors import REPORT_FAILED, AppError
from app.report import docx_engine, pdf_engine
from app.report.context import ReportContext, ReportImage, build_context
from app.report.filenames import report_filename
from app.report.i18n import tr
from app.schemas import (
    CalculationConfigIn,
    CalculationRequest,
    LayerIn,
    ReportOut,
    ReportRequest,
)
from app.services import chart_service, record_service
from app.services.calculation_service import calculate

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.models import CalculationRecord

logger = logging.getLogger(__name__)


def generate_report(db: Session, request: ReportRequest) -> ReportOut:
    """生成报告并落盘到 data/reports/。"""
    record = record_service.get_or_404(db, request.record_id)
    ctx = build_context(db, record, request.language)
    _ensure_chart_images(db, record, ctx)
    try:
        if request.format == "pdf":
            content = pdf_engine.render_pdf(ctx)
        else:
            content = docx_engine.render_docx(ctx)
    except Exception as exc:
        logger.exception("报告导出失败: %s", exc)
        raise AppError(REPORT_FAILED, "报告导出失败，请稍后重试", {"reason": str(exc)}) from exc
    filename = report_filename(ctx.scheme_name, request.language, request.format)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / filename).write_bytes(content)
    return ReportOut(
        filename=filename,
        url=f"/api/report/download/{quote(filename)}",
        format=request.format,
        size=len(content),
    )


# ---- T7.7 图表缺失自动补生成 ---------------------------------------------------


def _ensure_chart_images(
    db: Session, record: CalculationRecord, ctx: ReportContext
) -> None:
    """报告所需图表未生成时自动调用 M3 生成后嵌入（T7.7）。

    固定三张：光谱曲线图（由记录重算全光谱）、结构示意图、作物匹配图
    （仅当匹配数据含完整温度/湿度分项时）。单张图表失败不阻断报告，
    以占位说明代替。
    """
    lang = ctx.language
    images: list[ReportImage] = [
        _safe(lambda: _spectrum_image(db, record, lang), tr(lang, "chart_spectrum"), lang),
        _safe(lambda: _structure_image(db, record, ctx), tr(lang, "chart_structure"), lang),
    ]
    valid_match = [
        item
        for item in ctx.match_results
        if item.spectral is not None
        and item.temperature is not None
        and item.humidity is not None
    ]
    if valid_match:
        images.append(
            _safe(
                lambda: _match_image(db, record, ctx, valid_match),
                tr(lang, "chart_match"),
                lang,
            )
        )
    ctx.images = images


def _safe(builder: Any, caption: str, lang: str) -> ReportImage:
    """图表生成包装：失败时返回占位图（不阻断报告）。"""
    try:
        image = builder()
        if isinstance(image, ReportImage):
            return image
    except Exception as exc:  # 图表库异常统一降级为占位
        logger.warning("报告图表生成失败(%s): %s", caption, exc)
    return ReportImage(caption=caption)


def _spectrum_image(db: Session, record: CalculationRecord, lang: str) -> ReportImage:
    """光谱图：按记录 layers+config 重算全光谱后绘图。"""
    result = _recalculate(db, record)
    optical = result.optical
    cfg = CalculationConfigIn.model_validate(record.config or {})
    # 波段配置：PAR 固定 400~700 nm；长波从 config 取或默认 8000~14000 nm
    par_band = (400.0, 700.0)
    lw_band = (
        float(cfg.lw_band_min_nm) if cfg.lw_band_min_nm is not None else 8000.0,
        float(cfg.lw_band_max_nm) if cfg.lw_band_max_nm is not None else 14000.0,
    )
    log_x = cfg.grid_type == "log"
    fig = chart_service.render_spectrum_chart(
        optical.wavelengths_nm,
        optical.transmittance,
        optical.reflectance,
        optical.absorptance,
        lang=lang,
        log_x=log_x,
        par_band=par_band,
        lw_band=lw_band,
        par_mean_t=result.par.t_par if result.par else None,
        emissivity=result.longwave.emissivity if result.longwave else None,
    )
    try:
        uri = _fig_data_uri(db, record, fig, "spectrum")
    finally:
        plt.close(fig)
    return ReportImage(caption=tr(lang, "chart_spectrum"), data_uri=uri)


def _structure_image(db: Session, record: CalculationRecord, ctx: ReportContext) -> ReportImage:
    """结构示意图：由层结构绘制。"""
    fig = chart_service.render_structure_chart(
        [
            {"name": layer.material_name, "thickness_um": layer.thickness_um}
            for layer in ctx.layers
        ],
        lang=ctx.language,
    )
    try:
        uri = _fig_data_uri(db, record, fig, "structure")
    finally:
        plt.close(fig)
    return ReportImage(caption=tr(ctx.language, "chart_structure"), data_uri=uri)


def _match_image(
    db: Session, record: CalculationRecord, ctx: ReportContext, items: list[Any]
) -> ReportImage:
    """匹配图：M5 分项得分（0~100）转 0~1 后绘制雷达/条形图。"""
    fig = chart_service.render_match_chart(
        [item.name for item in items],
        {
            "spectrum_score": [float(item.spectral) / 100.0 for item in items],
            "temperature_score": [float(item.temperature) / 100.0 for item in items],
            "humidity_score": [float(item.humidity) / 100.0 for item in items],
        },
        overall=[float(item.total) / 100.0 for item in items],
        lang=ctx.language,
    )
    try:
        uri = _fig_data_uri(db, record, fig, "match")
    finally:
        plt.close(fig)
    return ReportImage(caption=tr(ctx.language, "chart_match"), data_uri=uri)


def _recalculate(db: Session, record: CalculationRecord) -> Any:
    """按记录 layers+config 重算全光谱（M2）。"""
    layers = record_service.get_layers(db, record.id)
    request = CalculationRequest(
        layers=[
            LayerIn(
                material_id=layer.material_id,
                thickness=layer.thickness,
                unit=layer.unit,
            )
            for layer in layers
        ],
        config=CalculationConfigIn.model_validate(record.config or {}),
    )
    return calculate(db, request)


def _fig_data_uri(
    db: Session, record: CalculationRecord, fig: Any, chart_type: str
) -> str:
    """Figure → 落盘（M3 save_chart）→ 读 PNG 转 base64，并关联到记录。"""
    files = save_chart(fig, chart_type)
    _append_record_charts(db, record, files)
    png_url = next(entry.url for entry in files if entry.format == "png")
    filename = png_url.rsplit("/", 1)[-1]
    payload = (CHARTS_DIR / filename).read_bytes()
    return f"data:image/png;base64,{base64.b64encode(payload).decode('ascii')}"


def _append_record_charts(db: Session, record: CalculationRecord, files: list[Any]) -> None:
    """把本次报告生成的图表文件追加到记录（M4 删除记录时联动清理）。"""
    record.charts = [
        *(record.charts or []),
        *[entry.model_dump() for entry in files],
    ]
    db.commit()
