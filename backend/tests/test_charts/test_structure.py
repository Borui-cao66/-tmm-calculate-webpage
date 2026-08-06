"""结构示意图测试（T3.5）：层数/顺序/颜色/标注与文件输出。"""

from __future__ import annotations

import io

import matplotlib
import matplotlib.pyplot as plt
import pytest

from app.charts.style import NATURE_PALETTE
from app.services.chart_service import render_structure_chart

matplotlib.use("Agg")


def _three_layers() -> list[dict]:
    return [
        {"name": "PE 外膜", "thickness_um": 100.0},
        {"name": "EVA 保温层", "thickness_um": 200.0},
        {"name": "PVC 内膜", "thickness_um": 150.0},
    ]


@pytest.fixture(autouse=True)
def _agg() -> None:
    assert matplotlib.get_backend().lower() == "agg"


def test_structure_three_layers() -> None:
    """3 层：3 个矩形，顺序与输入一致（x 坐标递增）。"""
    fig = render_structure_chart(_three_layers())
    ax = fig.axes[0]
    rects = [p for p in ax.patches if isinstance(p, plt.Rectangle)]
    assert len(rects) == 3
    xs = [r.get_x() for r in rects]
    assert xs == sorted(xs)
    # 宽度与厚度成正比（归一化）
    widths = [r.get_width() for r in rects]
    assert widths[0] == pytest.approx(100 / 450, abs=1e-6)
    assert widths[1] == pytest.approx(200 / 450, abs=1e-6)
    assert widths[2] == pytest.approx(150 / 450, abs=1e-6)
    plt.close(fig)


def test_structure_distinct_colors() -> None:
    """不同层使用不同填充色（取色板前 N 色）。"""
    fig = render_structure_chart(_three_layers())
    ax = fig.axes[0]
    colors = [p.get_facecolor() for p in ax.patches]
    assert len(set(map(tuple, colors))) == 3
    # 与色板一致（alpha 0.85 不改变 RGB）
    assert colors[0][:3] == pytest.approx(plt.matplotlib.colors.to_rgb(NATURE_PALETTE[0]), abs=1e-9)
    plt.close(fig)


def test_structure_annotations() -> None:
    """文本标注包含材料名与厚度。"""
    fig = render_structure_chart(_three_layers())
    ax = fig.axes[0]
    texts = [t.get_text() for t in ax.texts]
    joined = "\n".join(texts)
    assert "PE 外膜" in joined
    assert "厚度 100 μm" in joined
    assert "EVA 保温层" in joined
    assert "厚度 200 μm" in joined
    plt.close(fig)


def test_structure_bilingual() -> None:
    """中英文厚度标注与标题。"""
    fig_en = render_structure_chart(_three_layers(), lang="en")
    ax = fig_en.axes[0]
    joined = "\n".join(t.get_text() for t in ax.texts)
    assert "thickness 100" in joined
    assert "Multilayer Film Structure" in ax.get_title()
    plt.close(fig_en)


def test_structure_saves_png_svg() -> None:
    """结构图输出 PNG/SVG 非空。"""
    fig = render_structure_chart(_three_layers())
    png = io.BytesIO()
    svg = io.BytesIO()
    fig.savefig(png, format="png", dpi=300)
    fig.savefig(svg, format="svg")
    plt.close(fig)
    assert png.getvalue().startswith(b"\x89PNG")
    assert len(png.getvalue()) > 1000
    assert b"<svg" in svg.getvalue()


def test_structure_invalid_layer() -> None:
    """无效层数据抛 ValueError。"""
    with pytest.raises(ValueError):
        render_structure_chart([{"name": "无厚度层"}])
    with pytest.raises(ValueError):
        render_structure_chart([{"name": "负厚度", "thickness_um": -1.0}])
    with pytest.raises(ValueError):
        render_structure_chart([])
