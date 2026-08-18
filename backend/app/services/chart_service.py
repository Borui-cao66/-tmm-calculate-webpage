"""科研图表绘制服务（M3）。

每个 render_* 函数返回 matplotlib Figure，由调用方决定落盘
（T3.7 文件管理统一处理）。所有图表遵循 app.charts.style 统一样式，
文本走 i18n 文案表（zh/en）。
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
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
    from numpy.typing import NDArray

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

    高亮 PAR 与长波区段；7 项注释（T/R/A 图例、PAR/长波区段说明、关键指标）
    全部置于比例 1 上方的预留条带内，与曲线零重叠；横轴自适应 ±5% 边距
    + 6~8 个刻度。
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
    # 纵轴在比例 1 上方预留注释条带：数据区 0~1，条带 1.0~1.36
    ax.set_ylim(-0.02, 1.36)
    # 左侧比例分度：固定 0~1，间隔 0.2；标签与前端显示图一致（0/1 不带小数）
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0", "0.2", "0.4", "0.6", "0.8", "1"])
    ax.set_title(tr(lang, "spectrum_title"))

    # 顶部注释条带：7 项注释全部置于比例 1 上方预留空间，与曲线零重叠
    _draw_top_annotation_strip(
        ax,
        lang=lang,
        par_band=par_band,
        lw_band=lw_band,
        par_mean_t=par_mean_t,
        emissivity=emissivity,
    )
    return fig


def _text_width_frac(text: str) -> float:
    """估算文本宽度（axes 横向占比）：中文字符按全宽，其余按半宽。"""
    return sum(0.0175 if ord(ch) > 127 else 0.0088 for ch in text)


def _draw_top_annotation_strip(
    ax: Any,
    *,
    lang: str,
    par_band: tuple[float, float] | None,
    lw_band: tuple[float, float] | None,
    par_mean_t: float | None,
    emissivity: float | None,
) -> None:
    """在比例 1 上方的预留条带内排布 7 项注释。

    第一行（左起）：透射率 / 反射率 / 吸收率 彩色线段 + PAR 光合区 /
    长波热区 色块说明；第二行（右对齐）：PAR 平均透过率 / 长波发射率。
    文本过宽时自动缩小字号，保证不溢出绘图区。
    """
    seg_w = 0.030
    gap = 0.012
    inter_gap = 0.014
    swatch_w = 0.026
    swatch_h = 0.022
    line_y = 0.925
    metric_y = 0.805

    items: list[tuple[str, str, str]] = [
        ("line", tr(lang, "transmittance"), NATURE_PALETTE[0]),
        ("line", tr(lang, "reflectance"), NATURE_PALETTE[1]),
        ("line", tr(lang, "absorptance"), NATURE_PALETTE[2]),
    ]
    if par_band is not None:
        items.append(
            (
                "patch",
                tr(lang, "par_region") + f" ({int(par_band[0])}~{int(par_band[1])} nm)",
                PAR_BAND_COLOR,
            )
        )
    if lw_band is not None:
        items.append(
            (
                "patch",
                tr(lang, "lw_region") + f" ({int(lw_band[0] / 1000)}~{int(lw_band[1] / 1000)} μm)",
                LW_BAND_COLOR,
            )
        )

    total = 0.02
    for kind, label, _color in items:
        mark_w = seg_w if kind == "line" else swatch_w
        total += mark_w + gap + _text_width_frac(label) + inter_gap
    fontsize = max(7.2, min(9.0, 9.0 * 0.95 / max(total, 1e-6)))

    cursor = 0.02
    for kind, label, color in items:
        mark_w = seg_w if kind == "line" else swatch_w
        if kind == "line":
            ax.add_line(
                Line2D(
                    [cursor, cursor + mark_w],
                    [line_y, line_y],
                    transform=ax.transAxes,
                    color=color,
                    linewidth=2.0,
                    solid_capstyle="butt",
                    clip_on=False,
                )
            )
        else:
            ax.add_patch(
                Rectangle(
                    (cursor, line_y - swatch_h / 2),
                    swatch_w,
                    swatch_h,
                    transform=ax.transAxes,
                    facecolor=color,
                    edgecolor="#9e9e9e",
                    linewidth=0.6,
                    clip_on=False,
                )
            )
        ax.text(
            cursor + mark_w + gap,
            line_y,
            label,
            transform=ax.transAxes,
            ha="left",
            va="center",
            fontsize=fontsize,
            clip_on=False,
        )
        cursor += mark_w + gap + _text_width_frac(label) + inter_gap

    metrics = []
    if par_mean_t is not None:
        metrics.append(tr(lang, "par_mean", v=par_mean_t))
    if emissivity is not None:
        metrics.append(tr(lang, "emissivity", v=emissivity))
    if metrics:
        ax.text(
            0.98,
            metric_y,
            "　·　".join(metrics),
            transform=ax.transAxes,
            ha="right",
            va="center",
            fontsize=fontsize,
            clip_on=False,
        )


def render_tra_comparison_chart(
    schemes: Sequence[Mapping[str, Any]],
    lang: str = "zh",
) -> Figure:
    """TRA 光谱对比图（历史对比专用）：7 面板大图，每面板多方案曲线。

    面板排布顺序与性能计算显示模式一致：
    透射率 / 吸收率 / 反射率 / 吸收+透射 / 反射+透射 / 透射+反射 / 反射+透射+吸收。
    单量面板直接画线；双量面板用线型区分分量（实线=前量、虚线=后量）；
    三量面板用实线/虚线/点线区分 T/A/R。方案之间用颜色区分（共享图例）。
    """
    apply_style()
    if len(schemes) < 2:
        raise ValueError("TRA 光谱对比至少需要 2 个方案")
    wl_by_scheme: list[NDArray[np.float64]] = []
    for scheme in schemes:
        wl = np.asarray(scheme["wavelengths_nm"], dtype=np.float64)
        for key in ("transmittance", "reflectance", "absorptance"):
            values = np.asarray(scheme[key], dtype=np.float64)
            if values.shape != wl.shape or wl.size < 2:
                raise ValueError(f"方案「{scheme.get('name', '?')}」光谱数据非法")
        wl_by_scheme.append(wl)

    # 面板顺序与性能计算显示模式一致
    panels: list[tuple[str, tuple[tuple[str, str, str], ...]]] = [
        ("tra_t", (("transmittance", "-", ""),)),
        ("tra_a", (("absorptance", "-", ""),)),
        ("tra_r", (("reflectance", "-", ""),)),
        (
            "tra_at",
            (
                ("absorptance", "-", "tra_hint_solid"),
                ("transmittance", "--", "tra_hint_dashed"),
            ),
        ),
        (
            "tra_rt",
            (
                ("reflectance", "-", "tra_hint_solid"),
                ("transmittance", "--", "tra_hint_dashed"),
            ),
        ),
        (
            "tra_tr",
            (
                ("transmittance", "-", "tra_hint_solid"),
                ("reflectance", "--", "tra_hint_dashed"),
            ),
        ),
        (
            "tra_rta",
            (
                ("transmittance", "-", "tra_hint_solid"),
                ("absorptance", "--", "tra_hint_dashed"),
                ("reflectance", ":", "tra_hint_dotted"),
            ),
        ),
    ]

    n = len(schemes)
    colors = [NATURE_PALETTE[i % len(NATURE_PALETTE)] for i in range(n)]
    fig, axes = plt.subplots(
        2, 4, figsize=(16.0, 8.2), constrained_layout=True
    )
    axes_flat = np.atleast_1d(axes).ravel()

    wl_all = np.concatenate(wl_by_scheme)
    wl_min, wl_max = float(np.min(wl_all)), float(np.max(wl_all))
    span = max(wl_max - wl_min, 1.0)

    for panel_idx, (title_key, series_specs) in enumerate(panels):
        ax = axes_flat[panel_idx]
        for scheme_idx, scheme in enumerate(schemes):
            wl = wl_by_scheme[scheme_idx]
            for field, linestyle, _hint in series_specs:
                ax.plot(
                    wl,
                    np.asarray(scheme[field], dtype=np.float64),
                    color=colors[scheme_idx],
                    linestyle=linestyle,
                    linewidth=1.5,
                )
        # 面板标题：组合名 + 线型说明（多分量面板）
        hint_parts = []
        field_keys = {
            "transmittance": "tra_t",
            "absorptance": "tra_a",
            "reflectance": "tra_r",
        }
        for field, _linestyle, hint_key in series_specs:
            if not hint_key:
                continue
            field_name = tr(lang, field_keys[field])
            hint_parts.append(f"{tr(lang, hint_key)}：{field_name}")
        title = tr(lang, title_key)
        if hint_parts:
            title = f"{title}\n（{' · '.join(hint_parts)}）"
        ax.set_title(title, fontsize=10.5)
        ax.set_xlim(wl_min - 0.05 * span, wl_max + 0.05 * span)
        ax.set_ylim(-0.02, 1.02)
        ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_yticklabels(["0", "0.2", "0.4", "0.6", "0.8", "1"])
        if panel_idx >= 4:
            ax.set_xlabel(tr(lang, "wavelength_axis"))
        if panel_idx % 4 == 0:
            ax.set_ylabel(tr(lang, "ratio_axis"))

    # 第 8 个空位隐藏
    axes_flat[7].set_visible(False)
    fig.suptitle(tr(lang, "tra_comparison_title"), fontsize=TITLE_FONT_SIZE)
    # 方案共享图例：图底居中（保存时 tight bbox 已包含）
    fig.legend(
        [
            Line2D([0], [0], color=colors[i], lw=1.8)
            for i in range(n)
        ],
        [str(scheme.get("name", f"scheme{i + 1}")) for i, scheme in enumerate(schemes)],
        loc="lower center",
        bbox_to_anchor=(0.5, -0.045),
        ncol=min(n, 6),
        frameon=False,
        handlelength=2.0,
        columnspacing=1.2,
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


# 内置材料名中英对照（结构示意图英文模式使用；未收录名称保持原样显示）
MATERIAL_NAME_EN: dict[str, str] = {
    "聚乙烯膜（PE）": "Polyethylene film (PE)",
    "低密度聚乙烯膜（LDPE）": "LDPE film",
    "乙烯-醋酸乙烯酯膜（EVA）": "EVA film",
    "聚氯乙烯膜（PVC）": "PVC film",
    "聚酯膜（PET）": "PET film",
    "硅（Si）": "Silicon (Si)",
    "金（Au）": "Gold (Au)",
    "聚甲基丙烯酸甲酯（PMMA）": "PMMA",
    "硒化锌（ZnSe）": "ZnSe",
    "二氧化硅": "Silica (SiO₂)",
    "二氧化钛": "Titanium dioxide (TiO₂)",
}


def _localize_layer_name(name: str, lang: str) -> str:
    """结构图材料名本地化：英文模式优先用内置对照表，未收录保持原名。"""
    if lang != "zh":
        return MATERIAL_NAME_EN.get(name, name)
    return name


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
        name = _localize_layer_name(str(layer.get("name", "")), lang)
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
