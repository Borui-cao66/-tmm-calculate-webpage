"""作物匹配算法（M5）：光谱匹配 + 环境适应性 + 综合评分与三级兜底。

对应设计文档 detailed-design.md §5 M5：
1. 光谱匹配：加权余弦相似度（权重=作物需求谱 R，缺省 McCree RQE；
   被比较向量=透过率 T 与理想全透 U≡1），映射 0~100 分；
2. 环境适应性：温度（保温指数 ∝ (1−ε) + 作物温度区间）、湿度（区间适配 + 基线）；
3. 综合：total = w_spec·spectral + w_env·env（默认各 0.5）；
4. 三级兜底：无自定义谱→RQE 默认谱；仅光偏好→阈值评分；缺区间→子项"未评估"；
   完全无参数→"数据不足，无法评估"。

数据来源：McCree RQE 见 app.algorithms.mccree（McCree, K. J., 1972）。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from app.algorithms.mccree import mccree_rqe, par_weighted_transmittance

if TYPE_CHECKING:
    from numpy.typing import NDArray


def weighted_cosine_similarity(
    transmittance: NDArray[np.float64],
    demand_weight: NDArray[np.float64],
) -> float:
    """加权余弦相似度（0~1）。

    权重 = 作物光合需求谱 R；被比较向量 = 透过率 T 与理想全透 U≡1：

        cos = Σ R_i·T_i / (√Σ R_i · √Σ R_i·T_i²)

    满足边界：T≡0 → 0；T≡1 → 1。需求谱整体缩放不影响结果（比值不变）。
    """
    t = np.asarray(transmittance, dtype=np.float64)
    r = np.asarray(demand_weight, dtype=np.float64)
    if t.shape != r.shape or t.size < 2:
        raise ValueError("透过率与需求谱长度不一致或点数不足")
    if np.any(r < 0.0):
        raise ValueError("需求谱权重不能为负")
    denominator = float(np.sqrt(np.sum(r)) * np.sqrt(np.sum(r * t * t)))
    if denominator <= 0.0:
        return 0.0
    cos = float(np.sum(r * t)) / denominator
    return float(np.clip(cos, 0.0, 1.0))


def spectral_match_score(
    wavelengths_nm: NDArray[np.float64],
    transmittance: NDArray[np.float64],
    demand_wavelengths_nm: NDArray[np.float64],
    demand_weight: NDArray[np.float64],
) -> float:
    """光谱匹配得分（0~100 分）。

    贴合度 = 幅度因子 × 形状因子：
    - 幅度因子：需求谱加权有效透过率 T_eff = ∫R·T / ∫R（绝对透光水平）；
    - 形状因子：加权余弦相似度（与理想全透 U≡1 的形状贴合度）。

    需求谱整体缩放不影响得分（比值不变）。T≡0 → 0 分；T≡1 → 100 分。
    需求谱为空/与透过率无重叠时抛 ValueError（由调用方转为"未评估"）。
    """
    wl = np.asarray(wavelengths_nm, dtype=np.float64)
    t = np.asarray(transmittance, dtype=np.float64)
    d_wl = np.asarray(demand_wavelengths_nm, dtype=np.float64)
    d_w = np.asarray(demand_weight, dtype=np.float64)
    if wl.shape != t.shape or wl.size < 2:
        raise ValueError("波长与透过率数组长度不一致或点数不足")
    if d_wl.size != d_w.size or d_wl.size < 2:
        raise ValueError("需求谱波长与权重长度不一致或点数不足")
    lo = max(float(wl.min()), float(d_wl.min()))
    hi = min(float(wl.max()), float(d_wl.max()))
    if lo >= hi:
        raise ValueError("需求谱与透过率波长区间无重叠")
    mask = (wl >= lo) & (wl <= hi)
    if int(mask.sum()) < 2:
        raise ValueError("重叠波段内采样点不足")
    wl_m = wl[mask]
    t_m = t[mask]
    # 需求谱（稀疏点）线性插值到透过率网格；np.interp 要求波长升序
    r_m = np.interp(wl_m, d_wl, d_w)
    t_eff = float(np.sum(r_m * t_m) / np.sum(r_m))  # 幅度因子 T_eff
    shape = weighted_cosine_similarity(t_m, r_m)  # 形状因子（0~1）
    return float(np.clip(t_eff, 0.0, 1.0)) * shape * 100.0


def default_demand_curve(
    wavelengths_nm: NDArray[np.float64],
) -> NDArray[np.float64]:
    """McCree RQE 默认需求谱（插值到给定波长网格），作为无自定义谱时的兜底。"""
    wl = np.asarray(wavelengths_nm, dtype=np.float64)
    return np.array([mccree_rqe(float(x)) for x in wl], dtype=np.float64)


def par_effective_transmittance(
    wavelengths_nm: NDArray[np.float64],
    transmittance: NDArray[np.float64],
) -> float:
    """加权 PAR 有效透过率 T_PAR_w（0~1），供光偏好阈值评分使用。"""
    _, t_par_w = par_weighted_transmittance(wavelengths_nm, transmittance)
    return float(np.clip(t_par_w, 0.0, 1.0))


# ---- 环境适应性（T5.4）----
# 简化模型说明（详见 detailed-design.md §7 备注）：
# - 温度：夜间保温指数 ∝ (1−ε)（ε 高→长波散热快、保温差），映射为等效室温
#   T_eff = 环境气温 + 保温指数×参考保温温差；落在作物温度区间内 100 分，
#   超出按斜率线性衰减。环境气温/参考保温温差/衰减斜率为可配置经验基线。
# - 湿度：膜保湿性能暂以用户配置基线分代表（非强物理模型），环境湿度可提供时
#   再与作物湿度区间做适配（区间内 100 分，超出线性衰减）。


def temp_score(
    emissivity: float | None,
    opt_temp_min: float | None,
    opt_temp_max: float | None,
    *,
    ambient_temp: float = 10.0,
    span_max: float = 15.0,
    slope: float = 10.0,
) -> tuple[float, bool]:
    """温度子项评分（0~100）。

    返回 (score, evaluated)；长波发射率或作物温度区间缺失时 evaluated=False
    （子项标记"未评估"）。
    """
    if emissivity is None or opt_temp_min is None or opt_temp_max is None:
        return 0.0, False
    insulation = float(np.clip(1.0 - emissivity, 0.0, 1.0))  # 保温指数 ∝ (1−ε)
    t_eff = ambient_temp + insulation * span_max
    lo = min(float(opt_temp_min), float(opt_temp_max))
    hi = max(float(opt_temp_min), float(opt_temp_max))
    if lo <= t_eff <= hi:
        return 100.0, True
    dist = max(lo - t_eff, t_eff - hi)
    return max(0.0, 100.0 - slope * dist), True


def _range_fit_score(
    value: float, lo: float, hi: float, slope: float
) -> float:
    """区间适配：区间内 100 分，超出按斜率线性衰减（不低于 0）。"""
    lo, hi = min(lo, hi), max(lo, hi)
    if lo <= value <= hi:
        return 100.0
    dist = max(lo - value, value - hi)
    return max(0.0, 100.0 - slope * dist)


def humidity_score(
    humidity_min: float | None,
    humidity_max: float | None,
    *,
    baseline: float = 60.0,
    ambient_humidity: float | None = None,
    slope: float = 10.0,
) -> tuple[float, bool]:
    """湿度子项评分（0~100）。

    简化模型：膜保湿性能由用户配置基线分代表；环境相对湿度可提供时与作物
    湿度区间适配（各占 50%）。作物湿度区间缺失时 evaluated=False。
    """
    if humidity_min is None or humidity_max is None:
        return 0.0, False
    if ambient_humidity is None:
        return float(np.clip(baseline, 0.0, 100.0)), True
    interval = _range_fit_score(ambient_humidity, humidity_min, humidity_max, slope)
    return 0.5 * float(np.clip(baseline, 0.0, 100.0)) + 0.5 * interval, True


def env_score(
    temp: tuple[float, bool],
    humidity: tuple[float, bool],
) -> tuple[float, bool]:
    """环境适应性综合分（0~100）：温度、湿度各占 50%。

    两项均未评估 → evaluated=False；仅一项可评估 → 按该项归一化（权重缩放）。
    """
    scores = [s for s, ev in (temp, humidity) if ev]
    if not scores:
        return 0.0, False
    return float(np.mean(scores)), True


# ---- 综合评分与权重（T5.5）----


def total_score(
    spectral: tuple[float, bool],
    env: tuple[float, bool],
    w_spec: float = 0.5,
    w_env: float = 0.5,
) -> float | None:
    """综合评分：total = w_spec·spectral + w_env·env（按已评估子项权重归一化）。

    权重来自调用方（配置读取在 services 层）；未评估子项不计入分母。
    两项均未评估或权重和无效 → None（数据不足，无法评估）。
    """
    w_spec = float(np.clip(w_spec, 0.0, 1.0))
    w_env = float(np.clip(w_env, 0.0, 1.0))
    pairs: list[tuple[float, float]] = []
    if spectral[1]:
        pairs.append((float(spectral[0]), w_spec))
    if env[1]:
        pairs.append((float(env[0]), w_env))
    if not pairs:
        return None
    w_sum = sum(w for _, w in pairs)
    if w_sum <= 0.0:
        return None
    return sum(s * w for s, w in pairs) / w_sum


# ---- 三级兜底逻辑（T5.6）----
# 光偏好阈值经验值（喜光≥80%/中性≥65%/耐阴≥50%）见 detailed-design.md §5 M5，
# 可通过 thresholds 参数覆盖（"可配"）。

LIGHT_PREF_THRESHOLDS: dict[str, float] = {
    "喜光": 0.80,
    "中性": 0.65,
    "耐阴": 0.50,
}


def light_preference_score(
    t_par: float,
    light_preference: str,
    thresholds: dict[str, float] | None = None,
) -> tuple[float, bool]:
    """光偏好阈值评分（0~100）：T_PAR ≥ 阈值 → 100 分，低于按比例线性扣分。

    未知光偏好 → (0.0, False)（未评估）。
    """
    th = (thresholds or LIGHT_PREF_THRESHOLDS).get(light_preference)
    if th is None:
        return 0.0, False
    t_par = float(np.clip(t_par, 0.0, 1.0))
    if th <= 0.0:
        return 100.0, True
    return min(100.0, t_par / th * 100.0), True


def spectral_score_with_fallback(
    wavelengths_nm: NDArray[np.float64] | None,
    transmittance: NDArray[np.float64] | None,
    demand_points: list[tuple[float, float]] | None,
    *,
    light_preference: str | None = None,
    t_par: float | None = None,
    light_thresholds: dict[str, float] | None = None,
) -> tuple[float, bool]:
    """光谱子项评分（0~100），含三级兜底第 1、2 级：

    1. 有透过率光谱 → 用自定义需求谱评分；无自定义谱 → McCree RQE 默认谱；
    2. 无光谱数据但有 PAR 平均透过率 + 光偏好 → 阈值评分；
    3. 全无 → (0.0, False)（未评估，由调用方标记"数据不足"）。
    """
    if wavelengths_nm is not None and transmittance is not None:
        wl = np.asarray(wavelengths_nm, dtype=np.float64)
        t = np.asarray(transmittance, dtype=np.float64)
        if (
            wl.size >= 2
            and t.size == wl.size
            and np.all(np.isfinite(wl))
            and np.all(np.isfinite(t))
        ):
            try:
                if demand_points is not None and len(demand_points) >= 2:
                    d_wl = np.array([p[0] for p in demand_points], dtype=np.float64)
                    d_w = np.array([p[1] for p in demand_points], dtype=np.float64)
                else:
                    d_wl = wl
                    d_w = default_demand_curve(wl)
                return spectral_match_score(wl, t, d_wl, d_w), True
            except ValueError:
                pass  # 波段无重叠等 → 尝试第 2 级兜底
    if t_par is not None and light_preference is not None:
        return light_preference_score(t_par, light_preference, light_thresholds)
    return 0.0, False
