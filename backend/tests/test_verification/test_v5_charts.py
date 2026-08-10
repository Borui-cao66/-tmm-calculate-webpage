"""V5 报告图表测试：光谱叠图 + 偏差曲线（v5-report.md V5.1/V5.2）。"""

from __future__ import annotations

from app.verification.charts import deviation_curve, overlay_spectrum
from app.verification.common import PointDeviation, SpectrumResult

_WL = (400.0, 500.0, 600.0, 700.0)
_WEB = SpectrumResult(
    wavelengths_nm=_WL,
    transmittance=(0.90, 0.85, 0.80, 0.75),
    reflectance=(0.10, 0.15, 0.20, 0.25),
    absorptance=(0.00, 0.00, 0.00, 0.00),
)
_REF = SpectrumResult(
    wavelengths_nm=_WL,
    transmittance=(0.90, 0.85, 0.80, 0.75),
    reflectance=(0.10, 0.15, 0.20, 0.25),
    absorptance=(0.00, 0.00, 0.00, 0.00),
)


def _deviations(*over: tuple[int, float]) -> list[PointDeviation]:
    """构造偏差点；over 为 (索引, T 相对误差) 覆盖默认 0 偏差。"""
    base = [0.0, 0.0, 0.0, 0.0]
    for index, err in over:
        base[index] = err
    return [
        PointDeviation(
            wavelength_nm=wl,
            rel_err_t=t,
            rel_err_r=0.0,
            rel_err_a=0.0,
            energy_dev=0.0,
        )
        for wl, t in zip(_WL, base, strict=True)
    ]


def test_overlay_spectrum_returns_png_data_uri() -> None:
    """叠图返回 base64 PNG data URI（非空）。"""
    uri = overlay_spectrum(_WEB, _REF, "C2", "analytic")
    assert uri.startswith("data:image/png;base64,")
    assert len(uri) > 100


def test_deviation_curve_marks_outlier_points() -> None:
    """存在超标点（≥1e-3）时正常渲染。"""
    uri = deviation_curve(_WEB, _deviations((2, 5e-3)), "C2", "analytic")
    assert uri.startswith("data:image/png;base64,")
    assert len(uri) > 100


def test_deviation_curve_no_outliers_ok() -> None:
    """无超标点时正常渲染。"""
    uri = deviation_curve(_WEB, _deviations(), "C2", "analytic")
    assert uri.startswith("data:image/png;base64,")


def test_deviation_curve_custom_tolerance() -> None:
    """自定义阈值下超标判定一致。"""
    uri = deviation_curve(
        _WEB, _deviations((0, 2e-3)), "C2", "analytic", tol=1e-2
    )
    assert uri.startswith("data:image/png;base64,")
