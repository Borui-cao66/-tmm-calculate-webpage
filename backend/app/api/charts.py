"""图表 API（M3）：光谱/对比/匹配/结构 4 类图生成。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import matplotlib.pyplot as plt
from fastapi import APIRouter

from app.charts.storage import save_chart
from app.errors import VALIDATION_ERROR, AppError
from app.schemas import (
    ChartFilesOut,
    ComparisonChartIn,
    MatchChartIn,
    SpectrumChartIn,
    StructureChartIn,
)
from app.services import chart_service

if TYPE_CHECKING:
    from collections.abc import Callable

    from matplotlib.figure import Figure

router = APIRouter(prefix="/api/charts", tags=["charts"])


def _render_and_save(
    render: Callable[..., Figure],
    chart_type: str,
    lang: str,
    bbox_tight: bool = False,
    **kwargs: Any,
) -> ChartFilesOut:
    """渲染图表并落盘 PNG/SVG，返回文件清单。"""
    try:
        fig = render(lang=lang, **kwargs)
    except ValueError as exc:
        raise AppError(VALIDATION_ERROR, f"图表参数非法：{exc}", {}) from exc
    try:
        files = save_chart(fig, chart_type, bbox_tight=bbox_tight)
    finally:
        plt.close(fig)
    return ChartFilesOut(files=files)


@router.post("/spectrum", response_model=ChartFilesOut)
def spectrum_chart(req: SpectrumChartIn) -> ChartFilesOut:
    """光谱曲线图：T/R/A 三曲线 + PAR/长波高亮。"""
    return _render_and_save(
        chart_service.render_spectrum_chart,
        "spectrum",
        req.language,
        bbox_tight=True,
        wavelengths_nm=req.wavelengths_nm,
        transmittance=req.transmittance,
        reflectance=req.reflectance,
        absorptance=req.absorptance,
        log_x=req.log_x,
        par_band=req.par_band,
        lw_band=req.lw_band,
        par_mean_t=req.par_mean_t,
        emissivity=req.emissivity,
    )


@router.post("/comparison", response_model=ChartFilesOut)
def comparison_chart(req: ComparisonChartIn) -> ChartFilesOut:
    """性能对比图：≥2 方案多指标分组柱状图。"""
    return _render_and_save(
        chart_service.render_comparison_chart,
        "comparison",
        req.language,
        scheme_names=req.scheme_names,
        metrics=req.metrics,
    )


@router.post("/match", response_model=ChartFilesOut)
def match_chart(req: MatchChartIn) -> ChartFilesOut:
    """作物匹配图：≥2 作物雷达 / 单作物条形。"""
    scores = {
        "spectrum_score": req.spectrum_scores,
        "temperature_score": req.temperature_scores,
        "humidity_score": req.humidity_scores,
    }
    return _render_and_save(
        chart_service.render_match_chart,
        "match",
        req.language,
        crop_names=req.crops,
        scores=scores,
        overall=req.overall_scores,
    )


@router.post("/structure", response_model=ChartFilesOut)
def structure_chart(req: StructureChartIn) -> ChartFilesOut:
    """多层结构示意图。"""
    layers = [
        {"name": layer.name, "thickness_um": layer.thickness_um}
        for layer in req.layers
    ]
    return _render_and_save(
        chart_service.render_structure_chart,
        "structure",
        req.language,
        layers=layers,
    )
