"""V4 对比统计测试（纯函数，构造已知偏差数据验证）。"""

from __future__ import annotations

import pytest

from app.verification.common import (
    ComparisonInput,
    SpectrumResult,
)
from app.verification.compare import compare, compare_scalar, relative_error


def _spectrum(
    wl: tuple[float, ...],
    t: tuple[float, ...],
    r: tuple[float, ...] | None = None,
    a: tuple[float, ...] | None = None,
) -> SpectrumResult:
    """构造光谱；R/A 缺省按能量守恒补齐（A = 1 − R − T）。"""
    r = r if r is not None else tuple(1.0 - x for x in t)
    a = a if a is not None else tuple(
        1.0 - rv - tv for tv, rv in zip(t, r, strict=True)
    )
    return SpectrumResult(
        wavelengths_nm=wl, transmittance=t, reflectance=r, absorptance=a
    )


def test_relative_error_denominator_floor() -> None:
    """ref=0 时用分母下限，不死循环不抛错。"""
    assert relative_error(1e-9, 0.0) == pytest.approx(1e-3, abs=1e-12)
    assert relative_error(0.0, 0.0) == 0.0


def test_relative_error_normal() -> None:
    """普通值手算一致。"""
    assert relative_error(1.0, 0.5) == pytest.approx(1.0)
    assert relative_error(0.51, 0.5) == pytest.approx(0.02)


def test_compare_identical_pass() -> None:
    """网页=基准 → 全达标、pass。"""
    wl = (400.0, 500.0, 600.0)
    sp = _spectrum(wl, (0.9, 0.85, 0.8), r=(0.1, 0.15, 0.2))
    summary = compare(
        ComparisonInput(case_id="C2", reference_name="analytic", web=sp, reference=sp)
    )
    assert summary.pass_ is True
    assert summary.t_pass_ratio == pytest.approx(1.0)
    assert summary.t_max_err == 0.0
    assert summary.energy_max_dev == 0.0
    assert summary.failures == ()


def test_compare_single_point_2e3_still_pass() -> None:
    """单点 2e-3 相对误差（50 点中 1 点不达标）→ 达标率 0.98 ≥95% 且最大 <5e-3 → 仍 pass。

    构造：T=0.45, R=0.05, A=0.50；偏差 0.0009 使 T 相对误差 ≈2e-3（>1e-3 不达标，
    但 <5e-3），A 以能量守恒补偿，R 不变。
    """
    wl = tuple(float(x) for x in range(400, 900, 10))  # 50 点
    t_web = tuple(0.45 for _ in wl)
    t_ref = tuple(0.45 + (0.0009 if i == 0 else 0.0) for i in range(len(wl)))
    r_same = tuple(0.05 for _ in wl)  # R 显式一致
    a_web = tuple(0.50 for _ in wl)
    a_ref = tuple(0.50 - (0.0009 if i == 0 else 0.0) for i in range(len(wl)))
    web = SpectrumResult(
        wavelengths_nm=wl, transmittance=t_web, reflectance=r_same, absorptance=a_web
    )
    ref = SpectrumResult(
        wavelengths_nm=wl, transmittance=t_ref, reflectance=r_same, absorptance=a_ref
    )
    summary = compare(
        ComparisonInput(case_id="C2", reference_name="analytic", web=web, reference=ref)
    )
    # 相对误差：T≈2e-3、A≈1.8e-3，均 <5e-3；R 无偏差
    assert summary.t_max_err == pytest.approx(0.0009 / 0.4509, rel=1e-6)
    assert summary.a_max_err == pytest.approx(0.0009 / 0.4991, rel=1e-6)
    assert summary.t_pass_ratio == pytest.approx(49 / 50, rel=1e-6)
    assert summary.pass_ is True


def test_compare_max_error_6e3_fail() -> None:
    """最大绝对偏差 6e-3 → 相对误差 >5e-3 → 判 FAIL 且 failures 含该点。"""
    wl = (400.0, 500.0, 600.0)
    t_web = (0.9, 0.9, 0.9)
    t_ref = (0.9, 0.9 + 0.006, 0.9)
    web = _spectrum(wl, t_web)
    ref = _spectrum(wl, t_ref)
    summary = compare(
        ComparisonInput(case_id="C2", reference_name="analytic", web=web, reference=ref)
    )
    assert summary.pass_ is False
    assert any("500.0nm" in f for f in summary.failures)
    # 相对误差：0.006/0.906 ≈ 6.62e-3 > 5e-3
    assert summary.t_max_err == pytest.approx(0.006 / 0.906, rel=1e-6)


def test_compare_energy_deviation_fail() -> None:
    """网页 R+T+A=1.006（能量偏差 0.6%）→ 判 FAIL。"""
    wl = (400.0, 500.0)
    web = SpectrumResult(
        wavelengths_nm=wl,
        transmittance=(0.9, 0.9),
        reflectance=(0.1, 0.1),
        absorptance=(0.006, 0.006),  # R+T+A = 1.006，偏差 0.6%
    )
    ref = _spectrum(wl, (0.9, 0.9), r=(0.1, 0.1))
    summary = compare(
        ComparisonInput(case_id="C2", reference_name="analytic", web=web, reference=ref)
    )
    assert summary.energy_max_dev == pytest.approx(0.006, abs=1e-12)
    assert summary.pass_ is False


def test_compare_grid_mismatch_raises() -> None:
    """波长网格不一致 → ValueError。"""
    wl1 = (400.0, 500.0, 600.0)
    wl2 = (400.0, 501.0, 600.0)
    web = _spectrum(wl1, (0.9, 0.9, 0.9))
    ref = _spectrum(wl2, (0.9, 0.9, 0.9))
    with pytest.raises(ValueError):
        compare(
            ComparisonInput(
                case_id="C2", reference_name="analytic", web=web, reference=ref
            )
        )


def test_compare_length_mismatch_raises() -> None:
    """R/T/A 数组长度不一致 → ValueError。"""
    wl = (400.0, 500.0, 600.0)
    web = SpectrumResult(
        wavelengths_nm=wl,
        transmittance=(0.9, 0.9),
        reflectance=(0.1, 0.1, 0.1),
        absorptance=(0.0, 0.0, 0.0),
    )
    ref = _spectrum(wl, (0.9, 0.9, 0.9))
    with pytest.raises(ValueError):
        compare(
            ComparisonInput(
                case_id="C2", reference_name="analytic", web=web, reference=ref
            )
        )


def test_compare_scalar_pass_and_fail() -> None:
    """标量比对：1e-3 以内达标，1.5e-3 不达标。"""
    ok, err_ok = compare_scalar(1.0, 1.0, label="ε")
    assert ok is True and err_ok == 0.0
    ok2, _ = compare_scalar(1.0015, 1.0, label="ε")
    assert ok2 is False
