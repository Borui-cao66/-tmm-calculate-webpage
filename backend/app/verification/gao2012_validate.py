"""Gao 2012 论文 22 层 Ta2O5/SiO2 滤光片 —— 多层计算本地验证脚本。

数据来源
--------
L. Gao, F. Lemarchand, M. Lequime, "Exploitation of multiple incidence
spectrometric measurements for thin film reverse engineering",
Optics Express 20(14), 15734-15751 (2012).  DOI: 10.1364/OE.20.015734

已从论文全文确认的事实（2026-08-12 通过浏览器读取 Optica 全文）：
- 对象：22 层交替 Ta2O5/SiO2 的**陷波滤光片（notch filter），中心波长 430 nm**，
  法向抑制约 56%（§3.3）；部分层极薄（10~15 nm），属高难度反演案例；
- 实测：分光光度计 2 nm 间隔，法向 T、准法向 T/R，以及 20°/30°/45° 斜入射
  s/p 偏振 Rs/Rp（共 9 组光谱，§2）；
- 反演：多入射角 + Clustering Global Optimization（32 参数），物理解精度
  厚度 ~1.1 nm、折射率 ~2e-3（§3.3.2 / §4 结论）；
- 工艺：离子辅助电子束蒸发（IAD），基底 BK7 玻璃 ~170 µm（§2）；
- 注意：22 层厚度与实测光谱仅以图 12(a)/(b) 呈现（无文字表格），必须用
  WebPlotDigitizer 数字化；nk 取 refractiveindex.info 的 Gao 数据集（Ta2O5
  即本论文原数据，SiO2 为同课题组 2013 JEOS，工艺一致，与滤光片自洽）。

用法
----
  python -m app.verification.gao2012_validate --init-data   # 生成 CSV 数据模板
  python -m app.verification.gao2012_validate --selfcheck   # 多层机制自检（无需外部数据）
  python -m app.verification.gao2012_validate               # 实测数据对比验证

实测对比可选参数（默认值见 --help）：
  --angle 30 --pol s                入射角 / 偏振（Rs→s、Rp→p、T 按角度计算）
  --n-out 1.5                       出射介质折射率（滤光片在玻璃基底上时）
  --substrate-n 1.52 --substrate-um 1000   附加一层非相干玻璃基底（管线自动判相干）
  --abs-tol 0.01 --rel-tol 0.02     实测对比的绝对 / 相对容差

数据文件约定（reference_data/gao2012/，全部带表头）：
  stack.csv       layer,material,thickness_nm（material 与 nk_*.csv 文件名对应）
  nk_Ta2O5.csv    wavelength_nm,n,k
  nk_SiO2.csv     wavelength_nm,n,k
  measured_T.csv  wavelength_nm,T
  measured_R.csv  wavelength_nm,R（可选；按 --angle/--pol 计算对应通道）
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np

from app.algorithms.interpolation import interpolate_nk
from app.config import DEFAULT_ENERGY_TOL
from app.verification.common import DIV_EPSILON, REL_ERR_MAX, REL_ERR_THRESHOLD

# 数据目录（相对本模块：app/verification/reference_data/gao2012/）
DATA_DIR = Path(__file__).resolve().parent / "reference_data" / "gao2012"

# ---- selfcheck 用 22 层 λ/4 设计（文献常用折射率，非 Gao 实测结构）---------
SELFCHECK_N_HI = 2.10  # 高折射率层（类 Ta2O5）
SELFCHECK_N_LO = 1.46  # 低折射率层（类 SiO2）
SELFCHECK_CENTER_NM = 550.0
SELFCHECK_WL_MIN_NM = 400.0
SELFCHECK_WL_MAX_NM = 900.0
SELFCHECK_POINTS = 250

# ---- 实测对比默认容差（分光光度计 T/R 绝对精度一般 ~0.5%~1%）--------------
DEFAULT_ABS_TOL = 0.01
DEFAULT_REL_TOL = 0.02

# nk 数据三元组：(波长数组, n 数组, k 数组)
NkData = tuple[np.ndarray, np.ndarray, np.ndarray]


# --------------------------------------------------------------------------
# 数据加载
# --------------------------------------------------------------------------
def _load_csv(path: Path) -> np.ndarray:
    """读取带表头的 CSV，返回数值数组（列：wavelength_nm, ...）。"""
    if not path.is_file():
        raise FileNotFoundError(f"缺少数据文件：{path}")
    try:
        raw = np.genfromtxt(path, delimiter=",", skip_header=1, dtype=np.float64)
    except (OSError, ValueError) as exc:
        raise ValueError(f"CSV 解析失败：{path.name}（{exc}）") from exc
    if raw.ndim != 2 or raw.shape[0] < 2:
        raise ValueError(f"CSV 数据不足两行：{path.name}")
    if np.any(np.diff(raw[:, 0]) <= 0):
        raise ValueError(f"波长列非严格递增：{path.name}")
    return raw


def _load_stack(path: Path) -> list[tuple[str, float]]:
    """读取 22 层结构：返回 [(material, thickness_nm), ...]（按层序）。

    材料列是字符串，不能用 _load_csv（数值解析）处理，单独按文本解析。
    """
    if not path.is_file():
        raise FileNotFoundError(f"缺少数据文件：{path}")
    rows: list[tuple[str, float]] = []
    with path.open("r", encoding="utf-8") as fh:
        header = fh.readline().strip().split(",")
    if header[:3] != ["layer", "material", "thickness_nm"]:
        raise ValueError(f"stack.csv 表头应为 layer,material,thickness_nm：{path.name}")
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        if not line.strip():
            continue
        parts = line.strip().split(",")
        if len(parts) != 3:
            raise ValueError(f"stack.csv 行格式错误：{line}")
        try:
            rows.append((parts[1].strip(), float(parts[2])))
        except ValueError as exc:
            raise ValueError(f"stack.csv 厚度非数值：{line}") from exc
    if not rows:
        raise ValueError(f"stack.csv 无有效层数据：{path.name}")
    return rows


def _load_nk_map(
    data_dir: Path, materials: set[str]
) -> dict[str, NkData]:
    """按材料名加载 nk 曲线：{material: (wl, n, k)}，文件名 nk_<material>.csv。"""
    nk_map: dict[str, NkData] = {}
    for material in sorted(materials):
        path = data_dir / f"nk_{material}.csv"
        raw = _load_csv(path)
        if raw.shape[1] < 3:
            raise ValueError(f"nk_{material}.csv 至少需要 wavelength_nm,n,k 三列")
        nk_map[material] = (raw[:, 0], raw[:, 1], raw[:, 2])
    return nk_map


def _resolve_nk(
    material: str,
    wavelength_nm: float,
    nk_map: dict[str, NkData],
) -> complex:
    """单波长材料复折射率（n 对数-对数、k 线性插值，与线上管线一致）。"""
    wl, n, k = nk_map[material]
    nv, kv = interpolate_nk(
        np.array([wavelength_nm], dtype=np.float64), wl, n, k
    )
    return complex(float(nv[0]), float(kv[0]))


# --------------------------------------------------------------------------
# 网页管线光谱计算（复用 calculation_service，保证"验证的就是用户用的"）
# --------------------------------------------------------------------------
def compute_web_spectrum(
    wavelengths_nm: list[float],
    stack: list[tuple[str, float]],
    nk_map: dict[str, NkData] | None,
    *,
    angle_deg: float,
    polarization: str,
    n_out: float,
    substrate_n: float | None,
    substrate_um: float | None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """逐波长调用线上光学管线，返回 (T, R, A) 数组。

    层序：22 层膜 + 可选玻璃基底（管线按厚度自动判定相干/非相干）。
    """
    from app.services.calculation_service import _compute_wavelength

    thickness_nm = [d for (_m, d) in stack]
    if substrate_um is not None:
        thickness_nm.append(substrate_um * 1000.0)

    cfg: dict[str, Any] = {
        "n_out": n_out,
        "angle_incidence_deg": angle_deg,
        "polarization": polarization,
        "energy_tol": DEFAULT_ENERGY_TOL,
    }

    t_vals: list[float] = []
    r_vals: list[float] = []
    a_vals: list[float] = []
    for wl in wavelengths_nm:
        n_list: list[complex] = []
        for material, _d in stack:
            if nk_map is not None:
                n_list.append(_resolve_nk(material, wl, nk_map))
            else:  # selfcheck：常数层
                n_list.append(complex(float(material), 0.0))
        if substrate_n is not None:
            n_list.append(complex(substrate_n, 0.0))
        r, t, a, _algo, _inc = _compute_wavelength(n_list, thickness_nm, wl, cfg)
        t_vals.append(t)
        r_vals.append(r)
        a_vals.append(a)
    return (
        np.asarray(t_vals, dtype=np.float64),
        np.asarray(r_vals, dtype=np.float64),
        np.asarray(a_vals, dtype=np.float64),
    )


# --------------------------------------------------------------------------
# 实测数据对比（实验数据用绝对/相对混合容差，不能用参考库的 1e-3 相对误差）
# --------------------------------------------------------------------------
def compare_measured(
    web: np.ndarray,
    measured: np.ndarray,
    wavelengths_nm: np.ndarray,
    *,
    abs_tol: float,
    rel_tol: float,
    name: str,
) -> dict[str, Any]:
    """逐点对比 web 与实测，返回统计摘要。

    判定：|web − measured| ≤ max(abs_tol, rel_tol × |measured|) 记达标。
    """
    errs = np.abs(web - measured)
    tol = np.maximum(abs_tol, rel_tol * np.abs(measured))
    ok = errs <= tol
    pass_ratio = float(np.mean(ok)) if len(ok) else 0.0
    worst_idx = np.argsort(errs)[-10:][::-1]
    return {
        "name": name,
        "pass_ratio": pass_ratio,
        "max_abs_err": float(errs.max()) if len(errs) else 0.0,
        "mean_abs_err": float(errs.mean()) if len(errs) else 0.0,
        "rmse": float(np.sqrt(np.mean(errs**2))) if len(errs) else 0.0,
        "worst": [
            (float(wavelengths_nm[i]), float(errs[i]), float(web[i]), float(measured[i]))
            for i in worst_idx
        ],
        "n_points": len(web),
    }


# --------------------------------------------------------------------------
# 图表
# --------------------------------------------------------------------------
def _plot_compare(
    wavelengths_nm: np.ndarray,
    web: np.ndarray,
    reference: np.ndarray,
    *,
    title: str,
    ylabel: str,
    out_path: Path,
) -> None:
    """叠加图（web vs 实测/参考）+ 偏差图，英文标签避免中文字体问题。"""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(9, 7), sharex=True, constrained_layout=True
    )
    ax1.plot(wavelengths_nm, web, "b-", lw=1.2, label="Web (this project)")
    ax1.plot(
        wavelengths_nm, reference, "ro", ms=2.5, label="Measured/Reference"
    )
    ax1.set_ylabel(ylabel)
    ax1.set_title(title)
    ax1.legend()
    ax1.grid(alpha=0.3)

    errs = np.abs(web - reference)
    ax2.plot(wavelengths_nm, errs, "g-", lw=1.0)
    ax2.set_xlabel("Wavelength (nm)")
    ax2.set_ylabel("Abs deviation")
    ax2.grid(alpha=0.3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"  图表已保存：{out_path}")


# --------------------------------------------------------------------------
# 自检模式：22 层 λ/4 堆 vs 独立 tmm 库（验证多层计算机制本身）
# --------------------------------------------------------------------------
def _selfcheck(angle_deg: float, polarization: str, out_dir: Path) -> int:
    """用 22 层 λ/4 常数折射率堆验证多层 TMM 与独立 tmm 库的一致性。

    所有层均为薄层（λ/4），管线应全部走相干 TMM；对比采用参考库级
    相对误差阈值（1e-3 / 5e-3），与验证系统轨 B 判定一致。
    """
    from app.verification.reference.tmm_lib import coherent_tmm

    # 22 层交替：H,L,H,L,...（22 层以 L 收尾）
    thickness_nm: list[float] = []
    n_list_const: list[complex] = []
    for i in range(22):
        if i % 2 == 0:
            n_list_const.append(complex(SELFCHECK_N_HI, 0.0))
            thickness_nm.append(SELFCHECK_CENTER_NM / (4.0 * SELFCHECK_N_HI))
        else:
            n_list_const.append(complex(SELFCHECK_N_LO, 0.0))
            thickness_nm.append(SELFCHECK_CENTER_NM / (4.0 * SELFCHECK_N_LO))

    wavelengths_nm = np.linspace(
        SELFCHECK_WL_MIN_NM, SELFCHECK_WL_MAX_NM, SELFCHECK_POINTS
    )
    stack = [(f"{n.real:.4f}", d) for n, d in zip(n_list_const, thickness_nm, strict=True)]
    t_web, r_web, _a_web = compute_web_spectrum(
        list(wavelengths_nm),
        stack,
        None,
        angle_deg=angle_deg,
        polarization=polarization,
        n_out=1.0,
        substrate_n=None,
        substrate_um=None,
    )

    # 独立 tmm 库参考
    t_ref_list: list[float] = []
    r_ref_list: list[float] = []
    for wl in wavelengths_nm:
        n_list = [1.0, *n_list_const, 1.0]
        d_list = [float("inf"), *thickness_nm, float("inf")]
        r, t = coherent_tmm(polarization, n_list, d_list, angle_deg, float(wl))
        r_ref_list.append(r)
        t_ref_list.append(t)
    r_ref = np.asarray(r_ref_list)
    t_ref = np.asarray(t_ref_list)

    # 判定（与验证系统轨 B 相同标准）
    def _stats(web: np.ndarray, ref: np.ndarray) -> tuple[float, float]:
        errs = np.abs(web - ref) / np.maximum(np.abs(ref), DIV_EPSILON)
        return float(np.mean(errs < REL_ERR_THRESHOLD)), float(errs.max())

    t_ratio, t_max = _stats(t_web, t_ref)
    r_ratio, r_max = _stats(r_web, r_ref)
    pass_ = (
        t_ratio >= 0.95
        and t_max < REL_ERR_MAX
        and r_ratio >= 0.95
        and r_max < REL_ERR_MAX
    )

    print("=" * 64)
    print("Gao 2012 验证 · 自检模式：22 层 λ/4 堆（常数折射率）")
    print(f"  设计：Ta2O5 n={SELFCHECK_N_HI} / SiO2 n={SELFCHECK_N_LO}"
          f"，中心波长 {SELFCHECK_CENTER_NM} nm，{SELFCHECK_POINTS} 点")
    print(f"  对比：网页管线（vendored tmm）vs pip tmm 独立库"
          f"（angle={angle_deg}°，pol={polarization}）")
    print("-" * 64)
    print(f"  T 达标占比 {t_ratio:.2%}｜最大相对误差 {t_max:.2e}")
    print(f"  R 达标占比 {r_ratio:.2%}｜最大相对误差 {r_max:.2e}")
    print(f"  结论：{'PASS' if pass_ else 'FAIL'}")
    print("=" * 64)

    _plot_compare(
        wavelengths_nm, t_web, t_ref,
        title=f"Selfcheck: 22-layer stack T (angle={angle_deg}, {polarization})",
        ylabel="Transmittance", out_path=out_dir / "selfcheck_T.png",
    )
    return 0 if pass_ else 1


# --------------------------------------------------------------------------
# 实测模式：Gao 2012 数据对比
# --------------------------------------------------------------------------
def _measured_validate(
    data_dir: Path,
    *,
    angle_deg: float,
    polarization: str,
    n_out: float,
    substrate_n: float | None,
    substrate_um: float | None,
    abs_tol: float,
    rel_tol: float,
    out_dir: Path,
) -> int:
    """加载 Gao 2012 数据 CSV，计算 web 光谱并与实测对比。"""
    stack = _load_stack(data_dir / "stack.csv")
    materials = {m for m, _d in stack}
    nk_map = _load_nk_map(data_dir, materials)

    # 占位模板校验：n≤0 / 厚度≤0 说明数据尚未填入论文真实值
    for material, (_wl, n, _k) in nk_map.items():
        if np.any(n <= 0):
            raise ValueError(
                f"nk_{material}.csv 存在非正折射率（占位 n=0 未替换）。"
                "请用 WebPlotDigitizer 从论文图 5b 等数字化真实 nk 后填入。"
            )
    for material, d in stack:
        if d <= 0:
            raise ValueError(
                f"stack.csv 中 {material} 层厚度非正（占位 0 未替换）。"
                "请从论文 22 层设计表填入真实厚度。"
            )

    measured_t_raw = _load_csv(data_dir / "measured_T.csv")
    wl = measured_t_raw[:, 0]
    measured_t = measured_t_raw[:, 1]

    t_web, r_web, _a_web = compute_web_spectrum(
        list(wl), stack, nk_map,
        angle_deg=angle_deg, polarization=polarization,
        n_out=n_out, substrate_n=substrate_n, substrate_um=substrate_um,
    )

    print("=" * 64)
    print("Gao 2012 验证：22 层 Ta2O5/SiO2 滤光片实测对比")
    print(f"  结构：{len(stack)} 层｜入射角 {angle_deg}°｜偏振 {polarization}"
          f"｜出射 n={n_out}")
    if substrate_um is not None:
        print(f"  附加基底：n={substrate_n}，厚度 {substrate_um} μm（非相干）")
    print(f"  容差：绝对 {abs_tol} / 相对 {rel_tol}")

    results = [
        compare_measured(
            t_web, measured_t, wl, abs_tol=abs_tol, rel_tol=rel_tol, name="T"
        )
    ]
    r_path = data_dir / "measured_R.csv"
    if r_path.is_file():
        measured_r = _load_csv(r_path)[:, 1]
        results.append(
            compare_measured(
                r_web, measured_r, wl, abs_tol=abs_tol, rel_tol=rel_tol, name="R"
            )
        )

    print("-" * 64)
    overall = True
    for res in results:
        ok = res["pass_ratio"] >= 0.95
        overall &= ok
        print(f"  {res['name']}：达标占比 {res['pass_ratio']:.2%}"
              f"｜最大绝对偏差 {res['max_abs_err']:.4f}"
              f"｜RMSE {res['rmse']:.4f}｜点数 {res['n_points']}")
        if not ok:
            print("    最差 5 点（λ nm｜偏差｜web｜measured）：")
            for wl0, err, wv, mv in res["worst"][:5]:
                print(f"      {wl0:.1f}｜{err:.4f}｜{wv:.4f}｜{mv:.4f}")
    print(f"  结论：{'PASS' if overall else 'FAIL'}"
          f"（达标占比需 ≥95%）")
    print("=" * 64)

    _plot_compare(
        wl, t_web, measured_t,
        title=f"Gao2012 22-layer: T comparison (angle={angle_deg}, {polarization})",
        ylabel="Transmittance", out_path=out_dir / "measured_T.png",
    )
    return 0 if overall else 1


# --------------------------------------------------------------------------
# 模板生成
# --------------------------------------------------------------------------
def _init_data(data_dir: Path) -> None:
    """生成 Gao 2012 数据 CSV 模板（表头 + 占位行）。"""
    data_dir.mkdir(parents=True, exist_ok=True)

    stack = (
        "layer,material,thickness_nm\n"
        + "".join(
            f"{i},{'Ta2O5' if i % 2 == 1 else 'SiO2'},0.0\n"
            for i in range(1, 23)
        )
    )
    (data_dir / "stack.csv").write_text(stack, encoding="utf-8")

    nk_tmpl = "wavelength_nm,n,k\n400.0,0.0,0.0\n25000.0,0.0,0.0\n"
    for name in ("Ta2O5", "SiO2"):
        (data_dir / f"nk_{name}.csv").write_text(nk_tmpl, encoding="utf-8")

    meas_tmpl = "wavelength_nm,T\n400.0,0.0\n900.0,0.0\n"
    (data_dir / "measured_T.csv").write_text(meas_tmpl, encoding="utf-8")
    (data_dir / "measured_R.csv").write_text(
        "wavelength_nm,R\n400.0,0.0\n900.0,0.0\n", encoding="utf-8"
    )
    print(f"已生成数据模板：{data_dir}")
    print("  stack.csv        —— 22 层结构（材料名需与 nk_*.csv 对应）")
    print("  nk_Ta2O5.csv     —— 论文反演 nk（图 5b 等，数字化导出）")
    print("  nk_SiO2.csv      —— 同上")
    print("  measured_T.csv   —— 论文实测透过率（数字化导出）")
    print("  measured_R.csv   —— 可选：实测反射率")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m app.verification.gao2012_validate",
        description="Gao 2012 22 层 Ta2O5/SiO2 滤光片多层计算验证脚本。",
    )
    p.add_argument("--init-data", action="store_true", help="生成 CSV 数据模板")
    p.add_argument("--selfcheck", action="store_true", help="22 层 λ/4 自检（无需外部数据）")
    p.add_argument("--data-dir", type=Path, default=DATA_DIR, help="数据目录")
    p.add_argument("--out-dir", type=Path, default=None, help="图表输出目录（默认数据目录）")
    p.add_argument("--angle", type=float, default=0.0, help="入射角（°），默认 0")
    p.add_argument("--pol", default="s", choices=("s", "p"), help="偏振，默认 s")
    p.add_argument("--n-out", type=float, default=1.0, help="出射介质折射率，默认 1.0（空气）")
    p.add_argument("--substrate-n", type=float, default=None, help="可选：基底折射率")
    p.add_argument("--substrate-um", type=float, default=None, help="可选：基底厚度（μm）")
    p.add_argument("--abs-tol", type=float, default=DEFAULT_ABS_TOL, help="实测绝对容差，默认 0.01")
    p.add_argument("--rel-tol", type=float, default=DEFAULT_REL_TOL, help="实测相对容差，默认 0.02")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    out_dir = args.out_dir or args.data_dir
    try:
        if args.init_data:
            _init_data(args.data_dir)
            return 0
        if args.selfcheck:
            return _selfcheck(args.angle, args.pol, out_dir)
        return _measured_validate(
            args.data_dir,
            angle_deg=args.angle,
            polarization=args.pol,
            n_out=args.n_out,
            substrate_n=args.substrate_n,
            substrate_um=args.substrate_um,
            abs_tol=args.abs_tol,
            rel_tol=args.rel_tol,
            out_dir=out_dir,
        )
    except FileNotFoundError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        print("提示：先运行 --init-data 生成模板，再填入论文数字化数据。",
              file=sys.stderr)
        return 2
    except (ValueError, AssertionError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
