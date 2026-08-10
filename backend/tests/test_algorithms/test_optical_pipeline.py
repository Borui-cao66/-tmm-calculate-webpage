"""光学策略管线测试：单程透过率阈值判定、inc_tmm 计算、与对照实现一致。"""

from __future__ import annotations

import pytest

from app.algorithms.incoherent import incoherent_rt
from app.algorithms.optical_pipeline import COHERENCY_THRESHOLD, compute, decide_coherency
from app.algorithms.tmm import tmm_rt


def test_no_layers_air_glass_interface() -> None:
    """无膜层：裸界面 R = |(1-1.5)/(1+1.5)|² = 0.04，算法为 tmm。"""
    r, t, a, algo, inc = compute([], [], 600.0)
    assert r == pytest.approx(0.04, abs=1e-12)
    assert t == pytest.approx(0.96, abs=1e-12)
    assert a == pytest.approx(0.0, abs=1e-12)
    assert algo == "tmm"
    assert inc == ()


def test_transparent_layer_matches_old_tmm() -> None:
    """透明单层膜：结果与旧 tmm_rt 一致，全相干。"""
    n = complex(1.5, 0.0)
    r, t, a, algo, inc = compute([n], [150.0], 600.0)
    r2, t2, a2 = tmm_rt([n], [150.0], 600.0)
    assert (r, t, a) == pytest.approx((r2, t2, a2), abs=1e-12)
    assert algo == "tmm"
    assert inc == ()


def test_multilayer_matches_old_tmm() -> None:
    """多层透明堆栈：结果与旧 tmm_rt 一致。"""
    n_list = [complex(2.3, 0.0), complex(1.46, 0.0), complex(2.3, 0.0), complex(1.46, 0.0)]
    d_list = [65.2, 102.7, 65.2, 102.7]
    r, t, a, algo, inc = compute(n_list, d_list, 600.0)
    r2, t2, a2 = tmm_rt(n_list, d_list, 600.0)
    assert (r, t, a) == pytest.approx((r2, t2, a2), abs=1e-12)
    assert algo == "tmm"
    assert inc == ()


def test_absorbing_thick_layer_incoherent() -> None:
    """高 k 厚层：单程透过率远低于阈值 → 判非相干，结果与旧 incoherent_rt 一致。"""
    n = complex(1.5, 5.0)
    r, t, _a, algo, inc = compute([n], [1_000_000.0], 600.0)
    r2, t2, _a2 = incoherent_rt([n], [1_000_000.0], 600.0)
    assert (r, t) == pytest.approx((r2, t2), abs=1e-9)
    assert algo == "incoherent"
    assert inc == (0,)


def test_thin_absorbing_layer_still_coherent() -> None:
    """薄膜但吸收适中：单程透过率高于阈值 → 保持相干。"""
    # P = exp(-4π·k·d·cosθ/λ)；k=0.01, d=100nm, λ=600nm → P≈0.979 > 阈值
    n = complex(1.5, 0.01)
    _, _, _, algo, inc = compute([n], [100.0], 600.0)
    assert algo == "tmm"
    assert inc == ()


def test_decide_coherency_threshold_boundary() -> None:
    """阈值边界：构造 P 恰在 0.01 附近的层，判定随波长变化。"""
    # 固定 k·d/λ 比值：k=0.1, d=1000nm, λ=550nm → P=exp(-4π·0.1·1000/550)≈0.1017 > 阈值
    coherency = decide_coherency([complex(1.5, 0.1)], [1000.0], 550.0)
    assert coherency == ["c"]
    # λ 变大 → 衰减变小 → 仍相干；λ 变小 → 衰减增大 → 非相干
    coherency_short = decide_coherency([complex(1.5, 0.1)], [1000.0], 100.0)
    assert coherency_short == ["i"]


def test_oblique_p_polarization() -> None:
    """斜入射 p 偏振：正常计算且守恒。"""
    n = complex(1.5, 0.0)
    r, t, a, algo, _inc = compute([n], [150.0], 600.0, angle_deg=30.0, polarization="p")
    assert 0.0 <= r <= 1.0
    assert 0.0 <= t <= 1.0
    assert r + t + a == pytest.approx(1.0, abs=1e-9)
    assert algo == "tmm"


def test_mixed_coherency_two_layers() -> None:
    """两层混合：一层非相干、一层相干 → 部分相干计算。"""
    n_list = [complex(1.5, 5.0), complex(1.5, 0.0)]
    d_list = [1_000_000.0, 150.0]
    r, t, a, algo, inc = compute(n_list, d_list, 600.0)
    assert algo == "incoherent"
    assert inc == (0,)
    assert 0.0 <= r <= 1.0
    assert 0.0 <= t <= 1.0
    assert r + t + a == pytest.approx(1.0, abs=1e-9)


def test_invalid_input_raises() -> None:
    """非法输入（波长非正、偏振非法）抛出 ValueError。"""
    with pytest.raises(ValueError):
        compute([complex(1.5, 0.0)], [150.0], 0.0)
    with pytest.raises(ValueError):
        compute([complex(1.5, 0.0)], [150.0], 600.0, polarization="x")


def test_threshold_constant() -> None:
    """阈值常量取值 0.01（决策契约）。"""
    assert pytest.approx(0.01) == COHERENCY_THRESHOLD


def test_thick_transparent_layer_incoherent() -> None:
    """厚透明层（d/λ > 2）：无吸收也判非相干，避免非物理干涉条纹。

    100µm PE 在 5µm：d/λ=20，单程透过率 P=1（k=0）。物理上厚膜去相干，
    结果应为非相干双界面值：T=2n/(n²+1)≈0.9207，R≈0.0793（n=1.51，空气出射）。
    """
    n = complex(1.51, 0.0)
    r, t, a, algo, inc = compute([n], [100_000.0], 5000.0, n_out=1.0)
    assert algo == "incoherent"
    assert inc == (0,)
    assert r == pytest.approx(0.0793, abs=1e-4)  # 双界面非相干反射
    assert t == pytest.approx(0.9207, abs=1e-4)
    assert a == pytest.approx(0.0, abs=1e-9)
    assert r + t + a == pytest.approx(1.0, abs=1e-9)


def test_thin_transparent_layer_still_coherent() -> None:
    """薄透明层（d/λ < 2）：保持相干计算（干涉条纹物理存在）。"""
    n = complex(1.51, 0.0)
    _, _, _, algo, inc = compute([n], [300.0], 600.0)
    assert algo == "tmm"
    assert inc == ()
