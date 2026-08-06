"""图表统一样式模块测试（T3.1）。"""

from __future__ import annotations

import matplotlib
import matplotlib.pyplot as plt
import pytest

from app.charts import style

# 无头环境先行设置
matplotlib.use("Agg")


@pytest.fixture(autouse=True)
def _agg_env() -> None:
    """确保测试环境始终为 Agg 后端。"""
    assert matplotlib.get_backend().lower() == "agg"


def test_palette_is_valid_hex() -> None:
    """配色板：至少 6 色且全部为合法 6 位 hex 颜色。"""
    assert len(style.NATURE_PALETTE) >= 6
    for color in style.NATURE_PALETTE:
        assert len(color) == 7 and color.startswith("#")
        int(color[1:], 16)  # 非法 hex 会抛 ValueError


def test_apply_style_sets_rcparams() -> None:
    """apply_style 生效：字号、细网格、色板注入 prop_cycle。"""
    style.apply_style()
    rc = matplotlib.rcParams
    assert rc["font.size"] == style.AXIS_FONT_SIZE
    assert rc["axes.titlesize"] == style.TITLE_FONT_SIZE
    assert rc["axes.linewidth"] == 0.8
    assert rc["grid.alpha"] == 0.5
    assert rc["axes.grid"] is True
    assert rc["savefig.dpi"] == 300
    assert rc["svg.fonttype"] == "none"
    # prop_cycle 颜色与配色板一致
    cycle_colors = [c["color"] for c in rc["axes.prop_cycle"]]
    assert cycle_colors == style.NATURE_PALETTE


def test_apply_style_idempotent() -> None:
    """重复调用 apply_style 不报错、结果一致。"""
    style.apply_style()
    rc1 = list(matplotlib.rcParams["axes.prop_cycle"].by_key()["color"])
    style.apply_style()
    rc2 = list(matplotlib.rcParams["axes.prop_cycle"].by_key()["color"])
    assert rc1 == rc2


def test_highlight_bands_adds_two_spans() -> None:
    """PAR 与长波区段各添加一个浅色高亮背景。"""
    fig, ax = plt.subplots()
    style.highlight_bands(ax, par_range=(400.0, 700.0), lw_range=(8000.0, 14000.0))
    assert len(ax.patches) == 2
    assert all(p.get_zorder() == 0 for p in ax.patches)  # 位于数据层之下
    plt.close(fig)


def test_highlight_bands_optional_lw() -> None:
    """未指定长波段时仅 PAR 高亮。"""
    fig, ax = plt.subplots()
    style.highlight_bands(ax, lw_range=None)
    assert len(ax.patches) == 1
    plt.close(fig)
