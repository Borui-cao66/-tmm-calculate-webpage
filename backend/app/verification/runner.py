"""V0 编排器：验证主流程（test.md §6，v0-runner.md V0.2）。

流程：加载算例（内置 C1~C7 + 数据库组合）→ 逐例计算网页光谱 →
按 tracks 计算基准（analytic / tmm_lib / openfilters）→ V4 逐点对比
→ 汇总构建 VerificationReportContext → V5 渲染 HTML/PDF 报告。

关键约定：
- 网页光谱复用 calculation_service 的降级链（TMM→S-matrix→无干涉），
  保证"验证的就是用户用的"；材料算例 n/k 用 interpolate_nk 预插值；
- 基准不可用（ReferenceUnavailable）记录跳过、不中断整体；
- 降级触发记录（C7 期望触发）随算例写入报告。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from app.algorithms.interpolation import interpolate_nk, make_wavelength_grid
from app.config import DEFAULT_ENERGY_TOL
from app.models import Material, MaterialOptical
from app.verification.cases.loader import build_db_cases, load_builtin_cases
from app.verification.charts import deviation_curve, overlay_spectrum
from app.verification.common import (
    TRACK_ANALYTIC,
    TRACK_OPENFILTERS,
    TRACK_TMM_LIB,
    BenchmarkCase,
    ComparisonInput,
    PointDeviation,
    SpectrumResult,
)
from app.verification.compare import compare, relative_error
from app.verification.reference import ReferenceUnavailable
from app.verification.reference.analytic import analytic_spectrum
from app.verification.reference.openfilters import load as load_openfilters
from app.verification.reference.tmm_lib import spectrum as tmm_spectrum
from app.verification.report.context import (
    CaseComparisonResult,
    ReferenceResult,
    VerificationReportContext,
)

if TYPE_CHECKING:
    from numpy.typing import NDArray
    from sqlalchemy.orm import Session

# 报告轨道遍历顺序（固定，保证输出稳定）
_TRACK_ORDER = (TRACK_ANALYTIC, TRACK_TMM_LIB, TRACK_OPENFILTERS)

# OpenFilters 静态基准数据目录（相对本模块）
_OPENFILTERS_DATA_DIR = Path(__file__).resolve().parent / "reference_data"

# 材料名 → 复折射率 解析器（与 tmm_lib 契约一致）
NkResolver = Callable[[str, float], complex]


@dataclass(frozen=True)
class RunSummary:
    """一次验证运行的汇总结果。"""

    overall_pass: bool
    total: int  # 可用算例数（含未评估降级算例）
    evaluated: int  # 实际参与对比的算例数
    passed: int  # 全部基准达标的算例数
    failed: int  # 存在 FAIL 的算例数
    skipped: tuple[str, ...] = ()  # 加载时跳过的算例及原因
    notes: tuple[str, ...] = ()  # 全局备注（基准缺失汇总）
    reports: tuple[Path, ...] = field(default_factory=tuple)  # 输出报告路径


def run(
    db: Session,
    *,
    case_ids: tuple[str, ...] | None = None,
    db_only: bool = False,
    output_dir: Path | str | None = None,
    render_html: bool = True,
    render_pdf: bool = True,
    generate_charts: bool = True,
) -> RunSummary:
    """执行完整验证流程，输出 RunSummary。

    - case_ids：仅运行指定算例 id（如 ("C1","C3")）；None 运行全部；
    - db_only：仅运行数据库组合算例（build_db_cases）；
    - output_dir：报告输出目录（默认 data/verification_reports/）；
    - render_html / render_pdf：控制输出格式（冒烟测试可只渲染 HTML）。
    """
    resolve = _make_resolver(db)
    cases, skipped = _load_cases(db, case_ids=case_ids, db_only=db_only)

    results: list[CaseComparisonResult] = []
    notes: list[str] = []
    for case in cases:
        result = _evaluate_case(db, case, resolve, generate_charts=generate_charts)
        if result is not None:
            results.append(result)

    missing = _missing_references(results)
    if missing:
        notes.append(
            "基准缺失汇总：" + "；".join(f"{name}（{count} 算例）" for name, count in missing)
        )

    compared = [r for r in results if r.summaries]  # 有基准对比的算例参与判定
    overall_pass = all(
        all(s.pass_ for s in r.summaries) for r in compared
    )
    evaluated = len(results)
    passed = len([r for r in compared if all(s.pass_ for s in r.summaries)])
    failed = len(compared) - passed  # 仅计有基准对比且 FAIL 的算例（降级算例不计 FAIL）
    ctx = VerificationReportContext(
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        overall_pass=overall_pass,
        cases=tuple(results),
        skipped=tuple(skipped),
        notes=tuple(notes),
    )

    out_dir = Path(output_dir) if output_dir else None
    ts = datetime.now()
    reports: list[Path] = []
    if render_html:
        from app.verification.report.template import render_verification_html

        target = _report_path(out_dir, "html", ts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_verification_html(ctx), encoding="utf-8")
        reports.append(target)
    if render_pdf:
        from app.verification.report.renderer import write_pdf

        reports.append(write_pdf(ctx, output_path=_report_path(out_dir, "pdf", ts)))

    return RunSummary(
        overall_pass=overall_pass,
        total=len(cases),
        evaluated=evaluated,
        passed=passed,
        failed=failed,
        skipped=tuple(skipped),
        notes=tuple(notes),
        reports=tuple(reports),
    )


def _load_cases(
    db: Session,
    *,
    case_ids: tuple[str, ...] | None,
    db_only: bool,
) -> tuple[list[BenchmarkCase], list[str]]:
    """加载算例：内置（可选过滤）+ 数据库组合。"""
    if db_only:
        return build_db_cases(db), []

    skipped: list[str] = []
    cases: list[BenchmarkCase] = []
    builtin, skip_builtin = load_builtin_cases(db)
    skipped.extend(skip_builtin)
    builtin_by_id = {c.case_id: c for c in builtin}

    db_cases = build_db_cases(db)
    db_by_id = {c.case_id: c for c in db_cases}

    if case_ids is None:
        cases.extend(builtin)
        cases.extend(db_cases)
        return cases, skipped

    for cid in case_ids:
        if cid in builtin_by_id:
            cases.append(builtin_by_id[cid])
        elif cid in db_by_id:
            cases.append(db_by_id[cid])
        else:
            skipped.append(f"未找到算例 {cid}")
    return cases, skipped


def _make_resolver(db: Session) -> NkResolver:
    """构造材料名 → 复折射率 的解析器（带缓存，供网页/基准共用）。

    与线上管线一致：n 对数-对数、k 线性插值，区间外端点外推。
    """
    cache: dict[str, tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]] = {}

    def resolve(name: str, wavelength_nm: float) -> complex:
        if name not in cache:
            material = (
                db.query(Material).filter(Material.name == name).first()
            )
            if material is None:
                raise ValueError(f"材料「{name}」不存在")
            optical = (
                db.query(MaterialOptical)
                .filter(MaterialOptical.material_id == material.id)
                .order_by(MaterialOptical.wavelength_nm)
                .all()
            )
            if len(optical) < 2:
                raise ValueError(f"材料「{name}」光学数据不足 2 点")
            cache[name] = (
                np.array([o.wavelength_nm for o in optical], dtype=np.float64),
                np.array([o.n for o in optical], dtype=np.float64),
                np.array([o.k for o in optical], dtype=np.float64),
            )
        wl_data, n_data, k_data = cache[name]
        n, k = interpolate_nk(
            np.array([wavelength_nm], dtype=np.float64), wl_data, n_data, k_data
        )
        return complex(float(n[0]), float(k[0]))

    return resolve


def _calc_cfg(case: BenchmarkCase) -> dict[str, Any]:
    """算例配置 → 网页光学管线所需参数子集。"""
    cfg = case.config
    return {
        "n_out": cfg.n_out,
        "angle_incidence_deg": cfg.angle_deg,
        "polarization": cfg.polarization,
        "energy_tol": DEFAULT_ENERGY_TOL,
    }


def _case_layers_arrays(
    case: BenchmarkCase, grid: NDArray[np.float64], resolve: NkResolver
) -> list[tuple[NDArray[np.float64], NDArray[np.float64]]]:
    """各层 n/k 数组：常数层填充常数；材料层用解析器逐点插值。"""
    arrays: list[tuple[NDArray[np.float64], NDArray[np.float64]]] = []
    for layer in case.layers:
        if layer.n is not None:
            n_arr = np.full(grid.shape, layer.n.real, dtype=np.float64)
            k_arr = np.full(grid.shape, layer.n.imag, dtype=np.float64)
        else:
            assert layer.material_name is not None  # 材料层必有名称（loader 保证）
            vals = [resolve(layer.material_name, float(wl)) for wl in grid]
            n_arr = np.asarray([v.real for v in vals], dtype=np.float64)
            k_arr = np.asarray([v.imag for v in vals], dtype=np.float64)
        arrays.append((n_arr, k_arr))
    return arrays


def _web_spectrum(
    case: BenchmarkCase, resolve: NkResolver
) -> tuple[SpectrumResult, str]:
    """网页光谱：复用 calculation_service 降级链（与线上同一管线）。

    返回 (光谱, 降级说明)。降级说明为空串表示全部波长走 TMM。
    """
    from app.services.calculation_service import _compute_wavelength

    cfg = case.config
    grid = make_wavelength_grid(
        cfg.wavelength_min_nm,
        cfg.wavelength_max_nm,
        cfg.sample_points,
        cfg.grid_type,
    )
    layer_arrays = _case_layers_arrays(case, grid, resolve)
    thickness_nm = [layer.thickness_nm for layer in case.layers]
    cal_cfg = _calc_cfg(case)

    r_vals: list[float] = []
    t_vals: list[float] = []
    a_vals: list[float] = []
    degrade_events: list[tuple[int, str]] = []
    for i, wl in enumerate(grid):
        n_list = [complex(n[i], k[i]) for (n, k) in layer_arrays]
        r, t, a, algo, _inc = _compute_wavelength(
            n_list, thickness_nm, float(wl), cal_cfg
        )
        r_vals.append(r)
        t_vals.append(t)
        a_vals.append(a)
        if algo != "tmm":
            degrade_events.append((i, algo))

    note = _format_degrade_note(degrade_events, grid, case)
    return (
        SpectrumResult(
            wavelengths_nm=tuple(float(x) for x in grid),
            transmittance=tuple(t_vals),
            reflectance=tuple(r_vals),
            absorptance=tuple(a_vals),
        ),
        note,
    )


def _format_degrade_note(
    events: list[tuple[int, str]], grid: NDArray[np.float64], case: BenchmarkCase
) -> str:
    """降级事件 → 说明文本（连续区间合并）。"""
    if not events:
        if case.expect_degrade:
            return "期望触发降级链，但全部波长均走 TMM（未触发）"
        return ""
    parts: list[str] = []
    start_idx, algo = events[0]
    prev = start_idx
    for idx, cur_algo in events[1:]:
        if cur_algo == algo and idx == prev + 1:
            prev = idx
            continue
        parts.append(
            f"波长 {grid[start_idx]:.0f}~{grid[prev]:.0f} nm 触发降级链（{algo}）"
        )
        start_idx, algo = idx, cur_algo
        prev = idx
    parts.append(f"波长 {grid[start_idx]:.0f}~{grid[prev]:.0f} nm 触发降级链（{algo}）")
    if case.expect_degrade:
        return "；".join(parts)
    return "；".join(parts) + "（非预期降级，需关注）"


def _reference_for(
    track: str,
    case: BenchmarkCase,
    grid: NDArray[np.float64],
    resolve: NkResolver,
) -> ReferenceResult:
    """计算单基准光谱；不可用时返回 unavailable 标记（不抛出）。"""
    try:
        if track == TRACK_ANALYTIC:
            spectrum = analytic_spectrum(case, grid)
            if spectrum is None:
                return ReferenceResult(
                    name=track, spectrum=SpectrumResult((), (), (), ()),
                    mark="无解析解（材料层/期望降级算例）", unavailable=True,
                )
            return ReferenceResult(name=track, spectrum=spectrum)
        if track == TRACK_TMM_LIB:
            return ReferenceResult(
                name=track, spectrum=tmm_spectrum(case, grid, resolve=resolve)
            )
        if track == TRACK_OPENFILTERS:
            spectrum, mark = load_openfilters(case, _OPENFILTERS_DATA_DIR, web_grid=grid)
            return ReferenceResult(name=track, spectrum=spectrum, mark=mark)
    except ReferenceUnavailable as exc:
        return ReferenceResult(
            name=track, spectrum=SpectrumResult((), (), (), ()),
            mark=str(exc), unavailable=True,
        )
    except (ValueError, AssertionError) as exc:
        return ReferenceResult(
            name=track, spectrum=SpectrumResult((), (), (), ()),
            mark=f"计算失败：{exc}", unavailable=True,
        )
    raise AssertionError(f"未知基准来源：{track}")


def _evaluate_case(
    db: Session,
    case: BenchmarkCase,
    resolve: NkResolver,
    *,
    generate_charts: bool,
) -> CaseComparisonResult | None:
    """对单个算例：网页光谱 + 各基准对比 + 图表，返回对比结果。"""
    if not case.tracks and not case.expect_degrade:
        return None  # 无基准且非降级算例，跳过
    try:
        web, degrade_note = _web_spectrum(case, resolve)
    except Exception as exc:  # 网页计算失败：跳过该算例（不中断整体）
        return CaseComparisonResult(
            case_id=case.case_id,
            case_name=case.name,
            description=case.description,
            config=case.config,
            web=SpectrumResult((), (), (), ()),
            references=(),
            summaries=(),
            degrade_note=f"网页计算失败：{exc}",
        )

    grid = np.asarray(web.wavelengths_nm, dtype=np.float64)
    references: list[ReferenceResult] = []
    summaries = []
    images: list[str] = []
    for track in _TRACK_ORDER:
        if track not in case.tracks:
            continue
        ref = _reference_for(track, case, grid, resolve)
        references.append(ref)
        if ref.unavailable:
            continue
        summary = compare(
            ComparisonInput(
                case_id=case.case_id,
                reference_name=ref.name,
                web=web,
                reference=ref.spectrum,
            )
        )
        summaries.append(summary)
        if generate_charts:
            deviations = [
                PointDeviation(
                    wavelength_nm=float(wl),
                    rel_err_t=relative_error(wv, rv),
                    rel_err_r=relative_error(wr, rr),
                    rel_err_a=relative_error(wa, ra),
                    energy_dev=abs(wr + wv + wa - 1.0),
                )
                for wl, wv, wr, wa, rv, rr, ra in zip(
                    web.wavelengths_nm,
                    web.transmittance,
                    web.reflectance,
                    web.absorptance,
                    ref.spectrum.transmittance,
                    ref.spectrum.reflectance,
                    ref.spectrum.absorptance,
                    strict=True,
                )
            ]
            images.append(overlay_spectrum(web, ref.spectrum, case.name, ref.name))
            images.append(
                deviation_curve(web, deviations, case.name, ref.name)
            )

    return CaseComparisonResult(
        case_id=case.case_id,
        case_name=case.name,
        description=case.description,
        config=case.config,
        layers=case.layers,
        web=web,
        references=tuple(references),
        summaries=tuple(summaries),
        degrade_note=degrade_note,
        images=tuple(images),
    )


def _missing_references(results: list[CaseComparisonResult]) -> list[tuple[str, int]]:
    """统计各基准缺失（unavailable）的算例数。"""
    counts: dict[str, int] = {}
    for result in results:
        for ref in result.references:
            if ref.unavailable:
                counts[ref.name] = counts.get(ref.name, 0) + 1
    return sorted(counts.items())


def _report_path(output_dir: Path | None, ext: str, ts: datetime) -> Path:
    """报告输出路径：data/verification_reports/verification_<ts>.<ext>。"""
    from app.verification.report.renderer import report_path

    if output_dir is not None:
        return output_dir / f"verification_{ts:%Y%m%d_%H%M%S}.{ext}"
    # 默认目录与 PDF 引擎一致；直接构造，避免目录缺省差异
    return report_path(ts).parent / f"verification_{ts:%Y%m%d_%H%M%S}.{ext}"
