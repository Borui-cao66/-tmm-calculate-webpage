"""图表统一样式模块（M3/T3.1）。

遵循 nature-skill 制图规范：细轴、适度字号（轴 10.5pt/标题 12pt）、
色盲友好的 nature 风格色板、半透明细网格；PAR 区段与长波区段使用
不同浅色背景高亮。

用法：所有图表模块首先 `from app.charts.style import apply_style`，
绘图时 `apply_style()` 一次即可统一全局 rcParams。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import matplotlib as mpl
from cycler import cycler

from app.charts.fonts import configure_fonts

# 无头环境：后端服务只负责落盘文件，不弹窗显示
mpl.use("Agg")

if TYPE_CHECKING:
    from matplotlib.axes import Axes

# ---- 字号（pt）----
AXIS_FONT_SIZE = 10.5  # 轴标签/刻度
TITLE_FONT_SIZE = 12.0  # 标题
LEGEND_FONT_SIZE = 9.5  # 图例
TICK_FONT_SIZE = 9.0  # 刻度

# ---- nature 风格配色板（色盲友好，Paul Tol 系列精简版）----
NATURE_PALETTE: list[str] = [
    "#0072B2",  # 蓝
    "#D55E00",  # 橙红
    "#009E73",  # 绿
    "#CC79A7",  # 粉紫
    "#56B4E9",  # 天蓝
    "#E69F00",  # 橙黄
    "#999999",  # 灰
]

# ---- 光谱区段高亮（浅色背景，避免与数据线混淆）----
# PAR 光合有效区（400~700 nm）：浅绿
PAR_BAND_COLOR = "#E8F5E9"
# 长波热红外区（默认 8~14 μm）：浅橙
LW_BAND_COLOR = "#FFF3E0"


def apply_style() -> None:
    """应用统一样式到全局 matplotlib rcParams（幂等可重复调用）。

    含中文字体回退配置（M7 字体规则：中文字体缺失回退宋体）。
    """
    configure_fonts()
    mpl.rcParams.update(
        {
            # 字号
            "font.size": AXIS_FONT_SIZE,
            "axes.titlesize": TITLE_FONT_SIZE,
            "axes.labelsize": AXIS_FONT_SIZE,
            "xtick.labelsize": TICK_FONT_SIZE,
            "ytick.labelsize": TICK_FONT_SIZE,
            "legend.fontsize": LEGEND_FONT_SIZE,
            # 线宽与坐标轴粗细
            "lines.linewidth": 1.4,
            "axes.linewidth": 0.8,
            # 细、半透明网格，置于数据之下
            "axes.grid": True,
            "grid.linewidth": 0.4,
            "grid.alpha": 0.5,
            "grid.linestyle": "-",
            "axes.axisbelow": True,
            # 色板
            "axes.prop_cycle": cycler(color=NATURE_PALETTE),
            # 输出
            "figure.dpi": 100,
            "savefig.dpi": 300,
            # SVG 中文字符保留为文本而非转路径，便于字体回退与编辑
            "svg.fonttype": "none",
            # 图例规范
            "legend.frameon": False,
            "legend.handlelength": 1.6,
        }
    )


def highlight_bands(
    ax: Axes,
    par_range: tuple[float, float] | None = (400.0, 700.0),
    lw_range: tuple[float, float] | None = None,
) -> None:
    """为坐标轴叠加 PAR 与长波区段浅色背景高亮。

    高亮置于数据层之下（zorder=0），不遮挡曲线。
    """
    if par_range is not None:
        ax.axvspan(
            par_range[0], par_range[1],
            color=PAR_BAND_COLOR, alpha=0.9, zorder=0, linewidth=0,
        )
    if lw_range is not None:
        ax.axvspan(
            lw_range[0], lw_range[1],
            color=LW_BAND_COLOR, alpha=0.9, zorder=0, linewidth=0,
        )
