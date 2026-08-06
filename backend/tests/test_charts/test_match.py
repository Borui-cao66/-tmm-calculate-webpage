"""作物匹配图测试（T3.4）：≥2 作物雷达图、单作物条形图、i18n、输出。"""

from __future__ import annotations

import io

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pytest

from app.services.chart_service import render_match_chart

matplotlib.use("Agg")


def _scores(n: int) -> dict:
    rng = np.random.default_rng(n)
    return {
        "spectrum_score": [round(float(v), 3) for v in rng.uniform(0.3, 1.0, n)],
        "temperature_score": [round(float(v), 3) for v in rng.uniform(0.3, 1.0, n)],
        "humidity_score": [round(float(v), 3) for v in rng.uniform(0.3, 1.0, n)],
    }


@pytest.fixture(autouse=True)
def _agg() -> None:
    assert matplotlib.get_backend().lower() == "agg"


def test_radar_two_crops() -> None:
    """≥2 作物 → 极坐标雷达图，每作物一条闭合多边形。"""
    fig = render_match_chart(["番茄", "黄瓜"], _scores(2))
    ax = fig.axes[0]
    assert ax.name == "polar"
    # 每作物 1 条线 + 1 个填充多边形
    assert len(ax.lines) == 2
    assert len(ax.patches) == 2
    # 三个维度标签
    labels = [t.get_text() for t in ax.get_xticklabels()]
    assert len(labels) == 3
    assert "光谱匹配" in labels
    assert "温度匹配" in labels
    assert "湿度匹配" in labels
    plt.close(fig)


def test_radar_three_crops() -> None:
    """3 作物雷达图同样渲染。"""
    fig = render_match_chart(["番茄", "黄瓜", "生菜"], _scores(3))
    assert len(fig.axes[0].lines) == 3
    plt.close(fig)


def test_single_crop_bar_chart() -> None:
    """单作物 → 横向条形图，含 3 分项 + 综合得分。"""
    fig = render_match_chart(
        ["番茄"], _scores(1), overall=[0.82]
    )
    ax = fig.axes[0]
    assert ax.name != "polar"
    assert len(ax.patches) == 4  # 3 分项 + 综合
    ylabels = [t.get_text() for t in ax.get_yticklabels()]
    assert "综合得分" in ylabels
    plt.close(fig)


def test_match_missing_dimension_raises() -> None:
    """缺少维度抛 ValueError。"""
    with pytest.raises(ValueError):
        render_match_chart(["A", "B"], {"spectrum_score": [0.5, 0.6]})


def test_match_saves_png_svg() -> None:
    """雷达图输出 PNG/SVG 非空。"""
    fig = render_match_chart(["A", "B"], _scores(2))
    png = io.BytesIO()
    svg = io.BytesIO()
    fig.savefig(png, format="png", dpi=300)
    fig.savefig(svg, format="svg")
    plt.close(fig)
    assert png.getvalue().startswith(b"\x89PNG")
    assert b"<svg" in svg.getvalue()
