"""V0.1 公共数据结构测试。"""

from __future__ import annotations

from app.verification.common import (
    BenchmarkCase,
    CaseConfig,
    CaseLayer,
    ComparisonInput,
    ComparisonSummary,
    PointDeviation,
    SpectrumResult,
)


def test_dataclasses_constructible() -> None:
    """所有契约数据对象可构造。"""
    layer = CaseLayer(thickness_nm=100.0, n=1.5 + 0.0j)
    cfg = CaseConfig()
    case = BenchmarkCase(
        case_id="C1",
        name="测试",
        description="",
        config=cfg,
        layers=(layer,),
        tracks=frozenset({"analytic"}),
    )
    spectrum = SpectrumResult(
        wavelengths_nm=(400.0,),
        transmittance=(0.9,),
        reflectance=(0.1,),
        absorptance=(0.0,),
    )
    comp = ComparisonInput(
        case_id="C1",
        reference_name="analytic",
        web=spectrum,
        reference=spectrum,
    )
    dev = PointDeviation(
        wavelength_nm=400.0,
        rel_err_t=0.0,
        rel_err_r=0.0,
        rel_err_a=0.0,
        energy_dev=0.0,
    )
    summary = ComparisonSummary(
        reference_name="analytic",
        t_pass_ratio=1.0,
        t_max_err=0.0,
        r_pass_ratio=1.0,
        r_max_err=0.0,
        a_pass_ratio=1.0,
        a_max_err=0.0,
        energy_max_dev=0.0,
        pass_=True,
        failures=(),
    )
    assert case.layers == (layer,)
    assert comp.reference_name == "analytic"
    assert dev.energy_dev == 0.0
    assert summary.pass_ is True


def test_dataclasses_immutable() -> None:
    """frozen dataclass 不可修改。"""
    import pytest

    cfg = CaseConfig()
    with pytest.raises(AttributeError):
        cfg.angle_deg = 45.0  # type: ignore[misc]
