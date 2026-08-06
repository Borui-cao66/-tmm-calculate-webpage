"""性能对比图测试（T3.3）：2/5 方案、自动小图布局、i18n、文件输出。"""

from __future__ import annotations

import io

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pytest

from app.services.chart_service import render_comparison_chart

matplotlib.use("Agg")


def _metrics(n: int) -> dict:
    rng = np.random.default_rng(n)
    return {
        "thermal_conductivity": [round(float(v), 3) for v in rng.uniform(0.1, 0.5, n)],
        "emissivity_short": [round(float(v), 3) for v in rng.uniform(0.05, 0.9, n)],
        "par_t": [round(float(v), 3) for v in rng.uniform(0.6, 0.95, n)],
        "total_thickness": [round(float(v), 0) for v in rng.uniform(80, 500, n)],
    }


@pytest.fixture(autouse=True)
def _agg() -> None:
    assert matplotlib.get_backend().lower() == "agg"


def test_comparison_two_schemes() -> None:
    """2 方案：每指标一个柱、子图数=指标数。"""
    names = ["方案A", "方案B"]
    fig = render_comparison_chart(names, _metrics(2))
    axes = fig.axes
    visible = [ax for ax in axes if ax.get_visible()]
    assert len(visible) == 4
    for ax in visible:
        bars = ax.patches
        assert len(bars) == 2
        assert all(bar.get_height() > 0 for bar in bars)
    plt.close(fig)


def test_comparison_five_schemes() -> None:
    """5 方案：自动多行小图，柱数=5×指标数。"""
    names = [f"方案{i}" for i in range(5)]
    fig = render_comparison_chart(names, _metrics(5))
    visible = [ax for ax in fig.axes if ax.get_visible()]
    assert len(visible) == 4  # 指标数
    total_bars = sum(len(ax.patches) for ax in visible)
    assert total_bars == 4 * 5
    plt.close(fig)


def test_comparison_metric_titles_i18n() -> None:
    """子图标题按语言取文案。"""
    names = ["A", "B"]
    fig = render_comparison_chart(names, _metrics(2), lang="zh")
    titles = [ax.get_title() for ax in fig.axes if ax.get_visible()]
    assert "导热系数" in titles
    fig2 = render_comparison_chart(names, _metrics(2), lang="en")
    titles2 = [ax.get_title() for ax in fig2.axes if ax.get_visible()]
    assert "Thermal Conductivity" in titles2
    plt.close(fig)
    plt.close(fig2)


def test_comparison_invalid_input() -> None:
    """少于 2 方案或无指标抛 ValueError。"""
    with pytest.raises(ValueError):
        render_comparison_chart(["仅一个"], {"par_t": [0.5]})
    with pytest.raises(ValueError):
        render_comparison_chart(["A", "B"], {})


def test_comparison_saves_png_svg() -> None:
    """对比图输出 PNG/SVG 非空。"""
    fig = render_comparison_chart(["A", "B"], _metrics(2))
    png = io.BytesIO()
    svg = io.BytesIO()
    fig.savefig(png, format="png", dpi=300)
    fig.savefig(svg, format="svg")
    plt.close(fig)
    assert png.getvalue().startswith(b"\x89PNG")
    assert len(png.getvalue()) > 1000
    assert b"<svg" in svg.getvalue()
