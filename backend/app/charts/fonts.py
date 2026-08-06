"""图表中文字体管理（M3/T3.6）。

遵循 M7 字体规则：优先使用系统常见中文字体，缺失时回退宋体（SimSun）。
所有图表模块通过 style.apply_style() 自动获得中文字体支持。
"""

from __future__ import annotations

import matplotlib as mpl
from matplotlib import font_manager

# 优先候选（按显示效果排序）；SimSun 作为规则约定的最终兜底
PREFERRED_CHINESE_FONTS: tuple[str, ...] = (
    "Microsoft YaHei",
    "SimHei",
    "KaiTi",
    "DengXian",
    "SimSun",
    "NSimSun",
    "PingFang SC",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
)
FALLBACK_FONT = "SimSun"  # M7 字体规则约定的中文兜底字体


def resolve_chinese_font() -> str | None:
    """返回第一个可用的中文字体名；全部不可用时返回 None。"""
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in PREFERRED_CHINESE_FONTS:
        if name in available:
            return name
    return None


def configure_fonts() -> str | None:
    """配置 matplotlib 中文字体回退链；返回选中的字体名或 None。

    调用后 rcParams["font.sans-serif"] 以中文字体优先、DejaVu Sans 兜底，
    并修正负号显示。无可用中文字体时保持默认（不破坏其他字体）。
    """
    font = resolve_chinese_font()
    if font is None:
        return None
    mpl.rcParams["font.family"] = "sans-serif"
    mpl.rcParams["font.sans-serif"] = [font, "DejaVu Sans"]
    mpl.rcParams["axes.unicode_minus"] = False
    return font
