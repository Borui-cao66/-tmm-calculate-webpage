"""科研图表绘制服务（M3）。

每个 render_* 函数返回 matplotlib Figure，由调用方决定落盘
（T3.7 文件管理统一处理）。所有图表遵循 app.charts.style 统一样式，
文本走 i18n 文案表（zh/en）。
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import MaxNLocator

from app.charts.i18n import tr
from app.charts.style import (
    LW_BAND_COLOR,
    NATURE_PALETTE,
    PAR_BAND_COLOR,
    TITLE_FONT_SIZE,
    apply_style,
    highlight_bands,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from matplotlib.figure import Figure

# 默认光谱区段（与 M2 默认一致）
DEFAULT_PAR_BAND = (400.0, 700.0)
DEFAULT_LW_BAND = (8000.0, 14000.0)


def render_spectrum_chart(
    wavelengths_nm: Sequence[float],
    transmittance: Sequence[float],
    reflectance: Sequence[float],
    absorptance: Sequence[float],
    lang: str = "zh",
    log_x: bool = False,
    par_band: tuple[float, float] | None = DEFAULT_PAR_BAND,
    lw_band: tuple[float, float] | None = DEFAULT_LW_BAND,
    par_mean_t: float | None = None,
    emissivity: float | None = None,
) -> Figure:
    """光谱曲线图：x=波长（nm，线性/对数可选），y=T/R/A 三曲线。

    高亮 PAR 与长波区段；图例合并显示曲线与色块说明；横轴自适应 ±5% 边距
    + 6~8 个刻度；关键指标紧贴图例下方合并显示于右上角。
    """
    apply_style()
    wl = np.asarray(wavelengths_nm, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(8.0, 4.5), constrained_layout=True)
    # 先画高亮色块（zorder=0 置于底层），再叠加数据线
    highlight_bands(ax, par_range=par_band, lw_range=lw_band)
    ax.plot(wl, transmittance, color=NATURE_PALETTE[0], label=tr(lang, "transmittance"))
    ax.plot(wl, reflectance, color=NATURE_PALETTE[1], label=tr(lang, "reflectance"))
    ax.plot(wl, absorptance, color=NATURE_PALETTE[2], label=tr(lang, "absorptance"))

    if log_x:
        ax.set_xscale("log")
    # ---- 横轴自适应：范围 ±5% 边距，刻度数 6~8 个
    wl_min = float(np.min(wl))
    wl_max = float(np.max(wl))
    span = wl_max - wl_min
    if span <= 0:
        span = max(abs(wl_max), 1.0)
    margin = 0.05 * span
    if log_x:
        # 对数轴：乘性边距（wl/1.05 ~ wl*1.05），避免非正下界被 matplotlib 忽略
        # （300~25000nm 线性边距会得 -935，log 轴上被忽略导致左边界紧贴数据）
        ax.set_xlim(wl_min / 1.05, wl_max * 1.05)
    else:
        ax.set_xlim(wl_min - margin, wl_max + margin)
    # 线性 x 轴使用 MaxNLocator 控制主刻度 6~8 个
    if not log_x:
        ax.xaxis.set_major_locator(MaxNLocator(nbins=7, steps=[1, 2, 2.5, 5, 10]))

    ax.set_xlabel(tr(lang, "wavelength_axis"))
    ax.set_ylabel(tr(lang, "ratio_axis"))
    ax.set_ylim(-0.02, 1.05)
    # 左侧比例分度：固定 0~1，间隔 0.2；标签与前端显示图一致（0/1 不带小数）
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0", "0.2", "0.4", "0.6", "0.8", "1"])
    ax.set_title(tr(lang, "spectrum_title"))

    # 合并图例：3条曲线 + 2个波段色块说明（右上角，紧凑布局）
    legend_handles: list[Line2D | Patch] = [
        Line2D([0], [0], color=NATURE_PALETTE[0], lw=1.6),
        Line2D([0], [0], color=NATURE_PALETTE[1], lw=1.6),
        Line2D([0], [0], color=NATURE_PALETTE[2], lw=1.6),
    ]
    legend_labels: list[str] = [
        tr(lang, "transmittance"),
        tr(lang, "reflectance"),
        tr(lang, "absorptance"),
    ]
    if par_band is not None:
        legend_handles.append(Patch(facecolor=PAR_BAND_COLOR, edgecolor="none"))
        legend_labels.append(
            tr(lang, "par_region")
            + f" ({int(par_band[0])}~{int(par_band[1])} nm)"
        )
    if lw_band is not None:
        legend_handles.append(Patch(facecolor=LW_BAND_COLOR, edgecolor="none"))
        # 长波段值以 nm 存储，显示时转为 μm（8000 nm → 8 μm）
        legend_labels.append(
            tr(lang, "lw_region")
            + f" ({int(lw_band[0] / 1000)}~{int(lw_band[1] / 1000)} μm)"
        )
    ax.legend(
        legend_handles,
        legend_labels,
        loc="upper right",
        ncol=1,
        frameon=False,  # 无白底外框（nature-figure 规范 + 用户确认）
        handlelength=2.2,
        labelspacing=0.4,
    )

    # 关键指标（PAR 透过率 / 发射率）：放在坐标框内右中部，避免与右上角 5 项图例重叠
    annotations = []
    if par_mean_t is not None:
        annotations.append(tr(lang, "par_mean", v=par_mean_t))
    if emissivity is not None:
        annotations.append(tr(lang, "emissivity", v=emissivity))
    if annotations:
        # ha=right 右对齐；y=0.48 居中靠下，不压图例
        ax.text(
            0.98,
            0.48,
            "\n".join(annotations),
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=8.5,
            linespacing=1.6,
            bbox=None,
        )
    return fig


def render_comparison_chart(
    scheme_names: Sequence[str],
    metrics: Mapping[str, Sequence[float]],
    lang: str = "zh",
) -> Figure:
    """性能对比图：≥2 方案的指标分组柱状图，自动并列小图。

    参数：
        scheme_names: 方案名称列表（≥2）
        metrics: 指标名（i18n 键）→ 各方案取值序列，各序列长度与方案数一致
    """
    apply_style()
    if len(scheme_names) < 2:
        raise ValueError("对比图至少需要 2 个方案")
    keys = list(metrics.keys())
    if not keys:
        raise ValueError("缺少对比指标")
    for key, values in metrics.items():
        if len(values) != len(scheme_names):
            raise ValueError(
                f"指标「{key}」取值数({len(values)})与方案数({len(scheme_names)})不一致"
            )

    n = len(keys)
    cols = min(3, n)
    rows = math.ceil(n / cols)
    fig, axes = plt.subplots(
        rows, cols, figsize=(3.6 * cols, 3.1 * rows), constrained_layout=True
    )
    axes_flat = np.atleast_1d(axes).ravel()
    x = np.arange(len(scheme_names))
    # 颜色规则：≤5 方案用 nature 前 5 色区分；>5 方案所有柱子统一 #0072B2 蓝
    n_schemes = len(scheme_names)
    if n_schemes <= 5:
        bar_colors = [NATURE_PALETTE[i] for i in range(n_schemes)]
    else:
        bar_colors = [NATURE_PALETTE[0]] * n_schemes
    for idx, key in enumerate(keys):
        ax = axes_flat[idx]
        values = list(metrics[key])
        bars = ax.bar(x, values, width=0.6, tick_label=scheme_names, color=bar_colors)
        ax.set_title(tr(lang, key))
        ax.set_xticks(x)
        ax.set_xticklabels(scheme_names, rotation=12, ha="right")
        ax.grid(axis="y")
        # 柱顶标注数值
        for bar, value in zip(bars, values, strict=True):
            ax.text(
                bar.get_x() + bar.get_width() / 2, bar.get_height(),
                f"{value:.3g}", ha="center", va="bottom", fontsize=7.5,
            )
    for ax in axes_flat[n:]:
        ax.set_visible(False)
    fig.suptitle(tr(lang, "comparison_title"), fontsize=TITLE_FONT_SIZE)
    return fig


# 作物匹配雷达图维度（对应 i18n 文案键）
MATCH_DIMENSIONS = ("spectrum_score", "temperature_score", "humidity_score")


def render_match_chart(
    crop_names: Sequence[str],
    scores: Mapping[str, Sequence[float]],
    overall: Sequence[float] | None = None,
    lang: str = "zh",
) -> Figure:
    """作物匹配图：≥2 作物用雷达图（分项），单作物用横向条形图。

    参数：
        crop_names: 作物名称列表（≥1）
        scores: 分项名（i18n 键）→ 各作物得分（0~1），须包含三个匹配维度
        overall: 各作物综合得分（0~1，可选），单作物条形图时附加显示
    """
    apply_style()
    if not crop_names:
        raise ValueError("缺少作物数据")
    n_crops = len(crop_names)
    for dim in MATCH_DIMENSIONS:
        if dim not in scores:
            raise ValueError(f"缺少匹配维度「{dim}」")
        if len(scores[dim]) != n_crops:
            raise ValueError(f"维度「{dim}」取值数与作物数不一致")

    if n_crops == 1:
        return _match_bar_chart(crop_names[0], scores, overall, lang)

    # 雷达图（极坐标）
    fig, ax = plt.subplots(
        1, 1, figsize=(6.2, 6.2), subplot_kw={"projection": "polar"}
    )
    dims = list(MATCH_DIMENSIONS)
    angles = np.linspace(0.0, 2.0 * np.pi, len(dims), endpoint=False).tolist()
    angles += angles[:1]
    for idx, name in enumerate(crop_names):
        values = [float(scores[dim][idx]) for dim in dims]
        values += values[:1]
        line = ax.plot(angles, values, label=name, linewidth=1.8)[0]
        ax.fill(angles, values, color=line.get_color(), alpha=0.12)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels([tr(lang, dim) for dim in dims])
    ax.set_ylim(0.0, 1.0)
    ax.set_title(tr(lang, "match_title"), pad=22)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1))
    return fig


def _match_bar_chart(
    crop_name: str,
    scores: Mapping[str, Sequence[float]],
    overall: Sequence[float] | None,
    lang: str,
) -> Figure:
    """单作物横向条形图：三个分项 + 综合得分。"""
    labels = [tr(lang, dim) for dim in MATCH_DIMENSIONS]
    values = [float(scores[dim][0]) for dim in MATCH_DIMENSIONS]
    if overall is not None and overall:
        labels = [*labels, tr(lang, "overall_score")]
        values = [*values, float(overall[0])]
    fig, ax = plt.subplots(figsize=(6.0, 3.2), constrained_layout=True)
    y = np.arange(len(labels))[::-1]
    bars = ax.barh(y, values, height=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlim(0.0, 1.0)
    ax.grid(axis="x")
    ax.set_title(f"{tr(lang, 'match_title')}: {crop_name}")
    for bar, value in zip(bars, values, strict=True):
        ax.text(
            bar.get_width() + 0.01, bar.get_y() + bar.get_height() / 2,
            f"{value:.2f}", va="center", fontsize=8,
        )
    return fig


def render_structure_chart(
    layers: Sequence[Mapping[str, float | str]],
    lang: str = "zh",
) -> Figure:
    """多层结构示意图：水平横截面，各层不同填充色并标注材料名与厚度。

    参数：
        layers: 自入射侧起的层序列，每项含 name（材料名）与 thickness_um（厚度 μm）
    """
    apply_style()
    if not layers:
        raise ValueError("缺少层数据")
    thicknesses = []
    for layer in layers:
        try:
            thickness = float(layer["thickness_um"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"层缺少有效 thickness_um: {layer}") from None
        if thickness <= 0:
            raise ValueError("各层厚度必须为正")
        thicknesses.append(thickness)
    total = sum(thicknesses)
    if total <= 0:
        raise ValueError("总厚度必须为正")

    fig, ax = plt.subplots(figsize=(8.0, 2.6), constrained_layout=True)
    x = 0.0
    patches = []
    for idx, layer in enumerate(layers):
        width = thicknesses[idx] / total
        color = NATURE_PALETTE[idx % len(NATURE_PALETTE)]
        rect = ax.add_patch(
            Rectangle(
                (x, 0.0), width, 1.0,
                facecolor=color, edgecolor="white", linewidth=1.5, alpha=0.85,
            )
        )
        patches.append(rect)
        name = str(layer.get("name", ""))
        thickness_text = tr(lang, "layer_thickness", v=thicknesses[idx])
        ax.text(
            x + width / 2, 0.5, f"{name}\n{thickness_text}",
            ha="center", va="center", fontsize=9, color="white",
            linespacing=1.4,
        )
        x += width
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_aspect("auto")
    ax.axis("off")
    ax.set_title(tr(lang, "structure_title"))
    return fig
