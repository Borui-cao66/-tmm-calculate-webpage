"""作物匹配算法测试（M5/T5.3）：光谱匹配加权余弦。"""

from __future__ import annotations

import numpy as np
import pytest

from app.algorithms.matching_algo import (
    LIGHT_PREF_THRESHOLDS,
    default_demand_curve,
    env_score,
    humidity_score,
    light_preference_score,
    par_effective_transmittance,
    spectral_match_score,
    spectral_score_with_fallback,
    temp_score,
    total_score,
    weighted_cosine_similarity,
)

# McCree 默认需求谱（与 mccree.py 一致，测试用离散代表点）
_DEMAND_WL = np.array([400.0, 450.0, 500.0, 550.0, 600.0, 650.0, 700.0])
_DEMAND_W = np.array([0.23, 0.55, 0.84, 0.90, 0.96, 0.96, 0.58])


def _grid(n: int = 301) -> np.ndarray:
    return np.linspace(400.0, 700.0, n)


def test_full_transmission_scores_100() -> None:
    """T≡1 → 光谱匹配 100 分（验收）。"""
    score = spectral_match_score(_grid(), np.ones(301), _DEMAND_WL, _DEMAND_W)
    assert score == pytest.approx(100.0, abs=1e-6)


def test_zero_transmission_scores_0() -> None:
    """T≡0 → 光谱匹配 0 分（验收）。"""
    score = spectral_match_score(_grid(), np.zeros(301), _DEMAND_WL, _DEMAND_W)
    assert score == pytest.approx(0.0, abs=1e-6)


def test_half_transmission_scores_50() -> None:
    """T≡0.5 → 幅度因子 T_eff=0.5、形状因子=1 → 50 分（纯余弦会误给满分）。"""
    wl = _grid()
    score = spectral_match_score(wl, 0.5 * np.ones_like(wl), _DEMAND_WL, _DEMAND_W)
    assert score == pytest.approx(50.0, abs=1e-6)


def test_weight_scale_invariant() -> None:
    """需求谱整体缩放 k 倍，得分不变。"""
    wl = _grid()
    t = 0.8 * np.ones_like(wl)
    base = spectral_match_score(wl, t, _DEMAND_WL, _DEMAND_W)
    scaled = spectral_match_score(wl, t, _DEMAND_WL, _DEMAND_W * 3.0)
    assert base == pytest.approx(scaled, abs=1e-9)


def test_dense_transmittance_sparse_demand() -> None:
    """需求谱稀疏（每 25nm 一点）时插值到密网格仍正常评分。"""
    wl = _grid(601)
    t = np.interp(wl, _DEMAND_WL, _DEMAND_W)  # 透过率恰好等于需求谱形状
    score = spectral_match_score(wl, t, _DEMAND_WL, _DEMAND_W)
    # 加权余弦 ≤ 1，且形状贴近需求谱时应显著高于均匀低透
    assert 0.0 < score <= 100.0
    assert score > spectral_match_score(wl, 0.5 * np.ones_like(wl), _DEMAND_WL, _DEMAND_W)


def test_no_overlap_raises() -> None:
    """需求谱与透过率无重叠波段 → ValueError。"""
    with pytest.raises(ValueError):
        spectral_match_score(_grid(), np.ones(301), np.array([800.0, 900.0]), np.ones(2))


def test_too_few_points_raises() -> None:
    """点数不足 → ValueError。"""
    with pytest.raises(ValueError):
        weighted_cosine_similarity(np.ones(1), np.ones(1))
    with pytest.raises(ValueError):
        weighted_cosine_similarity(np.ones(3), np.ones(4))  # 长度不一致


def test_default_demand_curve_matches_mccree() -> None:
    """默认需求谱为 McCree RQE，插值结果与已知点一致。"""
    wl = _DEMAND_WL
    curve = default_demand_curve(wl)
    np.testing.assert_allclose(curve, _DEMAND_W, atol=1e-12)


def test_par_effective_transmittance_bounds() -> None:
    """T_PAR_w：T≡0 → 0；T≡1 → 1。"""
    wl = _grid()
    assert par_effective_transmittance(wl, np.zeros_like(wl)) == pytest.approx(0.0, abs=1e-9)
    assert par_effective_transmittance(wl, np.ones_like(wl)) == pytest.approx(1.0, abs=1e-9)


# ---- T5.4 环境适应性 ----
# 默认基线：ambient_temp=10℃、span_max=15℃、slope=10 分/℃


def test_temp_score_in_range() -> None:
    """ε=0.3 → 保温指数 0.7 → T_eff=10+0.7×15=20.5℃；番茄区间 [15,30] 内 → 100 分。"""
    score, ev = temp_score(0.3, 15.0, 30.0)
    assert ev is True
    assert score == pytest.approx(100.0, abs=1e-9)


def test_temp_score_outside_decays() -> None:
    """ε=0.9 → T_eff=11.5℃；生菜区间 [15,25] 外 3.5℃ → 100−35=65 分。"""
    score, ev = temp_score(0.9, 15.0, 25.0)
    assert ev is True
    assert score == pytest.approx(65.0, abs=1e-9)
    # 超出 10℃ → 衰减到 0 分
    far, _ = temp_score(0.95, 30.0, 35.0, ambient_temp=18.0, span_max=15.0)
    assert far == 0.0


def test_temp_score_low_emissivity_ranks_higher() -> None:
    """保温指数 ∝ (1−ε)：高温作物区间 [22,28] 下 ε 低（保温好）得分更高。"""
    s_low, _ = temp_score(0.2, 22.0, 28.0)  # T_eff=22 → 区间内 100
    s_high, _ = temp_score(0.6, 22.0, 28.0)  # T_eff=16 → 区间外 6℃ → 40
    assert s_low == pytest.approx(100.0, abs=1e-9)
    assert s_high == pytest.approx(40.0, abs=1e-9)
    assert s_low > s_high


def test_temp_score_missing_data_not_evaluated() -> None:
    """缺发射率或缺温区 → evaluated=False（T5.4 验收）。"""
    assert temp_score(None, 15.0, 30.0)[1] is False
    assert temp_score(0.3, None, 30.0)[1] is False


def test_humidity_score_baseline_only() -> None:
    """无环境湿度 → 仅用基线分（简化模型）。"""
    score, ev = humidity_score(60.0, 80.0, baseline=70.0)
    assert ev is True
    assert score == pytest.approx(70.0, abs=1e-9)


def test_humidity_score_with_ambient() -> None:
    """环境湿度 70% 落在番茄区间 [60,80] 内 → interval=100 → 0.5×60+50=80 分。"""
    score, ev = humidity_score(60.0, 80.0, ambient_humidity=70.0)
    assert ev is True
    assert score == pytest.approx(80.0, abs=1e-9)
    # 超出区间 → 衰减：环境湿度 50%（低于下限 10 个百分点，slope=5）→ interval=50
    low, _ = humidity_score(60.0, 80.0, ambient_humidity=50.0, slope=5.0)
    assert low == pytest.approx(0.5 * 60.0 + 0.5 * 50.0, abs=1e-9)


def test_humidity_score_missing_range_not_evaluated() -> None:
    """缺作物湿度区间 → evaluated=False。"""
    assert humidity_score(None, 80.0)[1] is False


def test_env_score_combination() -> None:
    """温度、湿度各占 50%；仅一项可评估时按该项归一化。"""
    total, ev = env_score((100.0, True), (80.0, True))
    assert ev is True
    assert total == pytest.approx(90.0, abs=1e-9)
    total, ev = env_score((100.0, True), (0.0, False))
    assert ev is True
    assert total == pytest.approx(100.0, abs=1e-9)
    total, ev = env_score((0.0, False), (0.0, False))
    assert ev is False
    assert total == 0.0


# ---- T5.5 综合评分与权重 ----


def test_total_score_default_weights() -> None:
    """默认权重 0.5/0.5：total = 0.5×80 + 0.5×60 = 70。"""
    total = total_score((80.0, True), (60.0, True))
    assert total == pytest.approx(70.0, abs=1e-9)


def test_total_score_weight_change_affects() -> None:
    """权重调整影响总分（T5.5 验收）。"""
    # 光谱 100、环境 0：权重全部给光谱 → 100；对半 → 50
    assert total_score((100.0, True), (0.0, True), w_spec=1.0, w_env=0.0) == pytest.approx(
        100.0, abs=1e-9
    )
    assert total_score((100.0, True), (0.0, True), w_spec=0.5, w_env=0.5) == pytest.approx(
        50.0, abs=1e-9
    )


def test_total_score_partial_evaluated_normalized() -> None:
    """环境未评估 → total 按已评估项权重归一化（=光谱分）。"""
    total = total_score((80.0, True), (0.0, False), w_spec=0.5, w_env=0.5)
    assert total == pytest.approx(80.0, abs=1e-9)


def test_total_score_not_evaluable() -> None:
    """两项均未评估 → None（数据不足）。"""
    assert total_score((0.0, False), (0.0, False)) is None


# ---- T5.6 三级兜底逻辑（4 种分支）----


def test_fallback_no_custom_spectrum_uses_mccree() -> None:
    """分支1：无自定义谱 → 用 McCree RQE 默认谱，仍为完整评分。"""
    wl = _grid()
    t = np.interp(wl, _DEMAND_WL, _DEMAND_W)
    score, ev = spectral_score_with_fallback(wl, t, None)
    assert ev is True
    expected = spectral_match_score(wl, t, wl, default_demand_curve(wl))
    assert score == pytest.approx(expected, abs=1e-9)


def test_fallback_custom_spectrum_used() -> None:
    """分支1：有自定义谱 → 用自定义谱评分（不等于默认谱结果）。"""
    wl = _grid()
    t = np.interp(wl, _DEMAND_WL, _DEMAND_W)
    custom = [(400.0, 1.0), (700.0, 1.0)]  # 平坦需求谱
    score_custom, ev = spectral_score_with_fallback(wl, t, custom)
    score_default, _ = spectral_score_with_fallback(wl, t, None)
    assert ev is True
    assert score_custom != pytest.approx(score_default, abs=1e-9)


def test_fallback_light_preference_threshold() -> None:
    """分支2：仅光偏好 + PAR 平均透过率 → 阈值评分。"""
    score, ev = spectral_score_with_fallback(
        None, None, None, light_preference="喜光", t_par=0.9
    )
    assert ev is True
    assert score == pytest.approx(100.0, abs=1e-9)  # 0.9/0.8 ≥ 1 → 100
    score, ev = spectral_score_with_fallback(
        None, None, None, light_preference="喜光", t_par=0.6
    )
    assert score == pytest.approx(75.0, abs=1e-9)  # 0.6/0.8 → 75
    score, ev = spectral_score_with_fallback(
        None, None, None, light_preference="耐阴", t_par=0.5
    )
    assert score == pytest.approx(100.0, abs=1e-9)


def test_light_preference_thresholds_configurable() -> None:
    """光偏好阈值可配：喜光阈值 0.9 时 t_par=0.8 → 88.9 分。"""
    score, ev = light_preference_score(
        0.8, "喜光", thresholds={"喜光": 0.9}
    )
    assert ev is True
    assert score == pytest.approx(100.0 * 0.8 / 0.9, abs=1e-9)
    # 默认阈值表存在且键完整
    assert set(LIGHT_PREF_THRESHOLDS) == {"喜光", "中性", "耐阴"}


def test_fallback_unknown_preference_not_evaluated() -> None:
    """未知光偏好 → 未评估。"""
    score, ev = spectral_score_with_fallback(
        None, None, None, light_preference="随意", t_par=0.9
    )
    assert (score, ev) == (0.0, False)


def test_fallback_spectrum_no_overlap_to_threshold() -> None:
    """光谱数据与需求谱波段无重叠 → 兜底到光偏好阈值评分。"""
    wl = _grid()
    t = np.ones_like(wl)
    score, ev = spectral_score_with_fallback(
        wl, t, [(800.0, 1.0), (900.0, 1.0)],
        light_preference="喜光", t_par=0.85,
    )
    assert ev is True
    assert score == pytest.approx(100.0, abs=1e-9)


def test_fallback_completely_missing_data() -> None:
    """分支4：完全无参数 → 光谱未评估，环境未评估 → total=None（数据不足）。"""
    spec, ev_spec = spectral_score_with_fallback(None, None, None)
    assert (spec, ev_spec) == (0.0, False)
    env, ev_env = env_score((0.0, False), (0.0, False))
    assert (env, ev_env) == (0.0, False)
    assert total_score((spec, ev_spec), (env, ev_env)) is None


def test_fallback_missing_env_range_partial() -> None:
    """分支3：缺湿度区间 → 湿度子项未评估，环境分按温度归一化。"""
    temp, ev_temp = temp_score(0.3, 15.0, 30.0)  # 100 分
    hum, ev_hum = humidity_score(None, 80.0)  # 未评估
    assert ev_temp is True and ev_hum is False
    env, ev_env = env_score((temp, ev_temp), (hum, ev_hum))
    assert ev_env is True
    assert env == pytest.approx(100.0, abs=1e-9)
    total = total_score((80.0, True), (env, ev_env), w_spec=0.5, w_env=0.5)
    assert total == pytest.approx(90.0, abs=1e-9)
