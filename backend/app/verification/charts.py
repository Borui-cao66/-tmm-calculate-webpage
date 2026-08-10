"""V5 报告图表（对比叠图 + 偏差曲线）。

复用现有图表样式（app.charts.style），输出 base64 data URI 供报告内嵌。
"""

from __future__ import annotations

import base64
import io
from typing import TYPE_CHECKING

import matplotlib.pyplot as plt

from app.charts.style import apply_style, highlight_bands

if TYPE_CHECKING:
    from matplotlib.figure import Figure

    from app.verification.common import PointDeviation, SpectrumResult

_LABELS = {"t": "透过率 T", "r": "反射率 R", "a": "吸收率 A"}


def _fig_to_data_uri(fig: Figure) -> str:
    """Figure → base64 PNG data URI。"""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    payload = buf.getvalue()
    return f"data:image/png;base64,{base64.b64encode(payload).decode('ascii')}"


def overlay_spectrum(
    web: SpectrumResult,
    reference: SpectrumResult,
    case_name: str,
    reference_name: str,
) -> str:
    """T/R/A 三子图：网页实线、基准虚线，同色系对比。"""
    apply_style()
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4), sharex=True)
    wl = web.wavelengths_nm
    series = (
        ("t", web.transmittance, reference.transmittance),
        ("r", web.reflectance, reference.reflectance),
        ("a", web.absorptance, reference.absorptance),
    )
    for ax, (key, web_vals, ref_vals) in zip(axes, series, strict=True):
        ax.plot(wl, web_vals, "-", linewidth=1.4, label="网页计算")
        ax.plot(wl, ref_vals, "--", linewidth=1.4, label=f"基准（{reference_name}）")
        ax.set_title(_LABELS[key])
        ax.set_ylim(-0.02, 1.02)
        ax.legend(loc="lower left", fontsize=8)
        highlight_bands(ax)
    fig.suptitle(f"{case_name} 光谱对比（网页 vs {reference_name}）", y=1.02)
    fig.supxlabel("波长（nm）")
    return _fig_to_data_uri(fig)


def deviation_curve(
    web: SpectrumResult,
    deviations: list[PointDeviation],
    case_name: str,
    reference_name: str,
    tol: float = 1e-3,
) -> str:
    """T/R/A 相对误差曲线（对数纵轴），标注超标点。"""
    apply_style()
    wl = web.wavelengths_nm
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.semilogy(
        wl,
        [max(d.rel_err_t, 1e-12) for d in deviations],
        "-",
        linewidth=1.4,
        label="透过率 T",
    )
    ax.semilogy(
        wl,
        [max(d.rel_err_r, 1e-12) for d in deviations],
        "-",
        linewidth=1.4,
        label="反射率 R",
    )
    ax.semilogy(
        wl,
        [max(d.rel_err_a, 1e-12) for d in deviations],
        "-",
        linewidth=1.4,
        label="吸收率 A",
    )
    ax.axhline(tol, color="#D55E00", linestyle="--", linewidth=1.0, label="达标阈值 1e-3")
    # 超标点标注
    over = [d for d in deviations if max(d.rel_err_t, d.rel_err_r, d.rel_err_a) >= tol]
    for d in over[:10]:
        ax.axvline(d.wavelength_nm, color="#999999", linewidth=0.6, alpha=0.6)
    ax.set_yscale("log")
    ax.set_ylim(1e-12, 1e1)
    ax.set_title(f"{case_name} 相对误差曲线（基准：{reference_name}）")
    ax.set_xlabel("波长（nm）")
    ax.legend(fontsize=8, loc="upper right")
    return _fig_to_data_uri(fig)
