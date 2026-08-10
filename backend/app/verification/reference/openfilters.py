"""V3 参考基准：OpenFilters 静态数据加载（test.md §3.2，轨 B）。

约定：
- 数据目录：app/verification/reference_data/
- 文件名：<case_id>__<config_hash>__{R,T,A}.csv（config_hash 由 CaseConfig 计算，
  配置变更后不误用旧数据）
- CSV 表头：wavelength_nm,R,T,A（每行一组完整三元组）
- 波长网格与算例网格不一致时按算例网格重采样（线性插值）并记录标记；
  真实数据由用户用 OpenFilters 导出后放入数据目录（V0 export-reference
  子命令生成可参考的输入模板）。

文件缺失或格式错误抛 ReferenceUnavailable。
"""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

import numpy as np

from app.verification.common import SpectrumResult
from app.verification.reference import ReferenceUnavailable

if TYPE_CHECKING:
    from pathlib import Path

    from numpy.typing import NDArray

    from app.verification.cases.model import BenchmarkCase, CaseConfig

CSV_HEADER = "wavelength_nm,R,T,A"


def config_hash(config: CaseConfig) -> str:
    """由算例配置计算稳定哈希（文件名一部分）。"""
    payload = json.dumps(
        {
            "n0": config.n0,
            "n_out": config.n_out,
            "angle_deg": config.angle_deg,
            "polarization": config.polarization,
            "wl_min": config.wavelength_min_nm,
            "wl_max": config.wavelength_max_nm,
            "points": config.sample_points,
            "grid": config.grid_type,
        },
        sort_keys=True,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]


def _csv_path(data_dir: Path, case_id: str, config: CaseConfig) -> Path:
    """R/T/A 三个 CSV 的文件路径（同一目录同名前缀）。"""
    prefix = f"{case_id}__{config_hash(config)}"
    return data_dir / f"{prefix}__spectrum.csv"


def template_csv(case: BenchmarkCase) -> str:
    """生成 OpenFilters 导出的输入模板（按算例波长网格）。"""
    grid = np.linspace(
        case.config.wavelength_min_nm,
        case.config.wavelength_max_nm,
        case.config.sample_points,
    )
    lines = [CSV_HEADER, *(f"{wl:.3f},0.0,0.0,0.0" for wl in grid)]
    return "\n".join(lines)


def load(
    case: BenchmarkCase,
    data_dir: Path,
    web_grid: NDArray[np.float64] | None = None,
) -> tuple[SpectrumResult, str]:
    """读取 OpenFilters 基准光谱，返回 (光谱, 处理标记)。

    web_grid：网页计算波长网格；提供时按该网格重采样（含"已重采样"标记）。
    未提供则按算例配置默认网格。
    """
    path = _csv_path(data_dir, case.case_id, case.config)
    if not path.is_file():
        raise ReferenceUnavailable(
            f"缺少 OpenFilters 基准数据：{path.name}"
            "（请用 OpenFilters 导出后放入 reference_data/）"
        )
    try:
        raw = np.genfromtxt(path, delimiter=",", skip_header=1, dtype=np.float64)
    except (OSError, ValueError) as exc:
        raise ReferenceUnavailable(f"OpenFilters 数据解析失败：{exc}") from exc
    if raw.ndim != 2 or raw.shape[0] < 2 or raw.shape[1] < 4:
        raise ReferenceUnavailable(f"OpenFilters 数据格式错误：{path.name}")
    wl = raw[:, 0]
    r = raw[:, 1]
    t = raw[:, 2]
    a = raw[:, 3]
    if np.any(np.diff(wl) <= 0):
        raise ReferenceUnavailable(f"OpenFilters 波长列非严格递增：{path.name}")

    if web_grid is None:
        web_grid = np.linspace(
            case.config.wavelength_min_nm,
            case.config.wavelength_max_nm,
            case.config.sample_points,
        )
    mark = ""
    if not np.array_equal(wl, web_grid):
        r = np.interp(web_grid, wl, r)
        t = np.interp(web_grid, wl, t)
        a = np.interp(web_grid, wl, a)
        mark = "已按网页网格重采样"
    return (
        SpectrumResult(
            wavelengths_nm=tuple(float(x) for x in web_grid),
            transmittance=tuple(float(x) for x in t),
            reflectance=tuple(float(x) for x in r),
            absorptance=tuple(float(x) for x in a),
        ),
        mark,
    )
