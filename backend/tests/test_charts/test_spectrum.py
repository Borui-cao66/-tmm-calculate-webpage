"""光谱曲线图测试（T3.2）：三曲线、图例、高亮、PNG/SVG 输出。"""

from __future__ import annotations

import io

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pytest

from app.services.chart_service import render_spectrum_chart

matplotlib.use("Agg")


def _sample_spectrum() -> dict:
    wl = np.linspace(300.0, 10000.0, 50)
    rng = np.random.default_rng(42)
    t = np.clip(0.9 - rng.normal(0, 0.02, wl.size), 0.0, 1.0)
    r = np.clip(0.05 + rng.normal(0, 0.01, wl.size), 0.0, 1.0)
    a = 1.0 - t - r
    return {"wl": wl, "t": t, "r": r, "a": a}


@pytest.fixture(autouse=True)
def _agg() -> None:
    assert matplotlib.get_backend().lower() == "agg"


def test_spectrum_three_lines_and_legend() -> None:
    """三曲线 T/R/A + 图例标签存在。"""
    d = _sample_spectrum()
    fig = render_spectrum_chart(
        d["wl"], d["t"], d["r"], d["a"],
        lang="zh", par_mean_t=0.85, emissivity=0.12,
    )
    ax = fig.axes[0]
    assert len(ax.lines) == 3
    labels = [line.get_label() for line in ax.lines]
    assert "透过率 T" in labels
    assert "反射率 R" in labels
    assert "吸收率 A" in labels
    legend = ax.get_legend()
    assert legend is not None
    plt.close(fig)


def test_spectrum_highlight_and_annotation() -> None:
    """PAR/长波高亮各 1 个区段；关键指标标注文本存在。"""
    d = _sample_spectrum()
    fig = render_spectrum_chart(
        d["wl"], d["t"], d["r"], d["a"],
        par_mean_t=0.85, emissivity=0.1234,
    )
    ax = fig.axes[0]
    assert len(ax.patches) == 2  # PAR + 长波
    # 标注框文本
    texts = [t.get_text() for t in ax.texts]
    joined = "\n".join(texts)
    assert "PAR 平均透过率 0.85" in joined
    assert "长波发射率 0.123" in joined
    plt.close(fig)


def test_spectrum_log_x() -> None:
    """log_x=True 时 x 轴为对数刻度。"""
    d = _sample_spectrum()
    fig = render_spectrum_chart(d["wl"], d["t"], d["r"], d["a"], log_x=True)
    assert fig.axes[0].get_xscale() == "log"
    fig2 = render_spectrum_chart(d["wl"], d["t"], d["r"], d["a"], log_x=False)
    assert fig2.axes[0].get_xscale() == "linear"
    plt.close(fig)
    plt.close(fig2)


def test_spectrum_saves_png_and_svg() -> None:
    """输出 PNG(300dpi) 与 SVG，文件均非空。"""
    d = _sample_spectrum()
    fig = render_spectrum_chart(
        d["wl"], d["t"], d["r"], d["a"], lang="en", par_mean_t=0.8, emissivity=0.1
    )
    png_buf = io.BytesIO()
    svg_buf = io.BytesIO()
    fig.savefig(png_buf, format="png", dpi=300)
    fig.savefig(svg_buf, format="svg")
    plt.close(fig)
    png_data = png_buf.getvalue()
    svg_data = svg_buf.getvalue()
    assert png_data.startswith(b"\x89PNG")  # PNG 魔数
    assert len(png_data) > 1000
    assert svg_data.startswith(b"<") or b"<svg" in svg_data[:200]
    assert b"<svg" in svg_data  # SVG 可解析
    assert b"Transmittance" in svg_data  # 英文图例文本保留


def test_spectrum_bilingual_title() -> None:
    """zh/en 标题与图例语言不同。"""
    d = _sample_spectrum()
    fig_zh = render_spectrum_chart(d["wl"], d["t"], d["r"], d["a"], lang="zh")
    fig_en = render_spectrum_chart(d["wl"], d["t"], d["r"], d["a"], lang="en")
    assert fig_zh.axes[0].get_title() != fig_en.axes[0].get_title()
    assert "Spectral" in fig_en.axes[0].get_title()
    plt.close(fig_zh)
    plt.close(fig_en)
