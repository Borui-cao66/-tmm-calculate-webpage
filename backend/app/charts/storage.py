"""图表文件管理（M3/T3.7）。

图表落盘至 data/charts/，命名 chart_{type}_{uuid}.png|.svg；
返回文件清单 [{type, format, url}]，url 指向静态文件服务挂载点。
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from app.config import CHARTS_DIR
from app.schemas import ChartFileOut

if TYPE_CHECKING:
    from pathlib import Path

    from matplotlib.figure import Figure

# 静态文件服务挂载前缀（main.py 挂载）
STATIC_URL_PREFIX = "/api/charts/files"

# 支持的输出格式（PNG 300dpi 供报告，SVG 供网页展示）
DEFAULT_FORMATS = ("png", "svg")


def save_chart(
    fig: Figure,
    chart_type: str,
    formats: tuple[str, ...] = DEFAULT_FORMATS,
    out_dir: Path | None = None,
    bbox_tight: bool = False,
) -> list[ChartFileOut]:
    """保存 figure 为指定格式文件，返回文件清单。

    文件名含随机 uuid，重复生成不冲突。out_dir 缺省为配置的 data/charts。
    bbox_tight=True 时以 tight bbox 落盘，保留坐标区外的图例（不裁切）。
    """
    directory = out_dir if out_dir is not None else CHARTS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    uid = uuid4().hex
    files: list[ChartFileOut] = []
    for fmt in formats:
        filename = f"chart_{chart_type}_{uid}.{fmt}"
        fig.savefig(
            directory / filename,
            format=fmt,
            dpi=300,
            bbox_inches="tight" if bbox_tight else None,
        )
        files.append(
            ChartFileOut(
                type=chart_type,
                format=fmt,
                url=f"{STATIC_URL_PREFIX}/{filename}",
            )
        )
    return files
