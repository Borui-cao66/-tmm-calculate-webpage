"""中文字体回退与缺字警告测试（T3.6）。"""

from __future__ import annotations

import io
import warnings

import matplotlib
import matplotlib.pyplot as plt
import pytest

from app.charts import fonts
from app.charts.style import apply_style
from app.services.chart_service import render_spectrum_chart

matplotlib.use("Agg")


def test_resolve_chinese_font() -> None:
    """系统存在可用中文字体时返回其名称。"""
    font = fonts.resolve_chinese_font()
    if font is None:  # 无中文字体的环境跳过
        pytest.skip("系统无可用中文字体")
    available = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
    assert font in available


def test_configure_fonts_sets_sans_serif() -> None:
    """配置后 sans-serif 以中文字体优先、DejaVu Sans 兜底。"""
    font = fonts.configure_fonts()
    if font is None:
        pytest.skip("系统无可用中文字体")
    sans = list(matplotlib.rcParams["font.sans-serif"])
    assert sans[0] == font
    assert "DejaVu Sans" in sans
    assert matplotlib.rcParams["axes.unicode_minus"] is False


def test_apply_style_includes_chinese_font() -> None:
    """apply_style 自动配置中文字体。"""
    apply_style()
    if fonts.resolve_chinese_font() is None:
        pytest.skip("系统无可用中文字体")
    sans = list(matplotlib.rcParams["font.sans-serif"])
    assert sans[0] in fonts.PREFERRED_CHINESE_FONTS


def test_no_missing_glyph_warning() -> None:
    """配置字体后渲染中文图表无缺字警告。"""
    if fonts.resolve_chinese_font() is None:
        pytest.skip("系统无可用中文字体")
    apply_style()
    wl = [400.0, 500.0, 600.0, 700.0]
    t = [0.8, 0.85, 0.9, 0.92]
    r = [0.1, 0.08, 0.05, 0.04]
    a = [0.1, 0.07, 0.05, 0.04]
    fig = render_spectrum_chart(wl, t, r, a)
    buf = io.BytesIO()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fig.savefig(buf, format="png")
    plt.close(fig)
    missing = [w for w in caught if "missing from font" in str(w.message)]
    assert missing == []
