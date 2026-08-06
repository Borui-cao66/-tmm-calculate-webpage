"""图表文件管理测试（T3.7）：落盘、命名、URL、重复生成不冲突。"""

from __future__ import annotations

import re

import matplotlib
import matplotlib.pyplot as plt

from app.charts.storage import save_chart
from app.config import CHARTS_DIR

matplotlib.use("Agg")

_UUID_PATTERN = re.compile(r"^chart_(\w+)_([0-9a-f]{32})\.(png|svg)$")


def _make_fig():
    fig, ax = plt.subplots()
    ax.plot([1, 2, 3], [1, 2, 3])
    return fig


def test_save_chart_writes_files(tmp_path) -> None:
    """PNG/SVG 均落盘，命名符合 chart_{type}_{uuid}.{fmt}。"""
    files = save_chart(_make_fig(), "spectrum", out_dir=tmp_path)
    assert len(files) == 2
    for entry in files:
        filename = entry.url.rsplit("/", 1)[-1]
        match = _UUID_PATTERN.match(filename)
        assert match is not None
        assert match.group(1) == "spectrum"
        assert match.group(3) == entry.format
        assert (tmp_path / filename).exists()
        assert (tmp_path / filename).stat().st_size > 0
    plt.close("all")


def test_save_chart_unique_names(tmp_path) -> None:
    """两次生成文件名不同（uuid 随机，不冲突）。"""
    files1 = save_chart(_make_fig(), "spectrum", out_dir=tmp_path)
    files2 = save_chart(_make_fig(), "spectrum", out_dir=tmp_path)
    names1 = [f.url.rsplit("/", 1)[-1] for f in files1]
    names2 = [f.url.rsplit("/", 1)[-1] for f in files2]
    assert names1 != names2
    assert len(set(names1 + names2)) == 4
    plt.close("all")


def test_save_chart_url_format(tmp_path) -> None:
    """URL 指向静态文件服务前缀。"""
    files = save_chart(_make_fig(), "structure", formats=("png",), out_dir=tmp_path)
    assert files[0].url.startswith("/api/charts/files/chart_structure_")
    assert files[0].type == "structure"
    assert files[0].format == "png"
    plt.close("all")


def test_save_chart_creates_dir(tmp_path) -> None:
    """目标目录不存在时自动创建。"""
    nested = tmp_path / "a" / "b"
    files = save_chart(_make_fig(), "match", out_dir=nested)
    assert nested.exists()
    assert (nested / files[0].url.rsplit("/", 1)[-1]).exists()
    plt.close("all")


def test_static_url_accessible(client) -> None:
    """落盘文件可通过静态 URL 访问（T3.7 验收）。"""
    files = save_chart(_make_fig(), "spectrum")
    try:
        for entry in files:
            resp = client.get(entry.url)
            assert resp.status_code == 200
            assert len(resp.content) > 0
    finally:
        for entry in files:
            (CHARTS_DIR / entry.url.rsplit("/", 1)[-1]).unlink(missing_ok=True)
        plt.close("all")
