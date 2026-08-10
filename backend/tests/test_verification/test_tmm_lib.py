"""V3 参考基准接入测试（tmm 库 + OpenFilters 静态数据）。"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pytest

from app.verification.cases.builtin import builtin_cases
from app.verification.reference import ReferenceUnavailable
from app.verification.reference.analytic import analytic_spectrum
from app.verification.reference.openfilters import (
    CSV_HEADER,
    config_hash,
    load,
    template_csv,
)
from app.verification.reference.tmm_lib import available, coherent_tmm, spectrum

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture()
def c2() -> object:
    by_id = {c.case_id: c for c in builtin_cases()}
    return by_id["C2"]


@pytest.fixture()
def web_grid() -> np.ndarray:
    return np.linspace(400.0, 1000.0, 7)


def test_tmm_available_in_env() -> None:
    """当前环境已安装 tmm → available() 为 True。"""
    assert available() is True


def test_tmm_matches_analytic_bare() -> None:
    """裸界面：tmm 库 R=0.04，与解析一致。"""
    r, t = coherent_tmm(
        "s", [1.0 + 0.0j, 1.5 + 0.0j], [np.inf, np.inf], 0.0, 600.0
    )
    assert r == pytest.approx(0.04, abs=1e-6)
    assert t == pytest.approx(0.96, abs=1e-6)


def test_tmm_matches_analytic_single_layer(c2: object, web_grid: np.ndarray) -> None:
    """C2 单层透明膜：tmm 库光谱与解析基准一致（<1e-6）。"""
    ref = analytic_spectrum(c2, web_grid)  # type: ignore[arg-type]
    tmm = spectrum(c2, web_grid)  # type: ignore[arg-type]
    assert ref is not None
    for i, _ in enumerate(web_grid):
        assert tmm.transmittance[i] == pytest.approx(ref.transmittance[i], abs=1e-6)
        assert tmm.reflectance[i] == pytest.approx(ref.reflectance[i], abs=1e-6)
        assert tmm.absorptance[i] == pytest.approx(ref.absorptance[i], abs=1e-6)


def test_tmm_absorptance_conservation(c2: object, web_grid: np.ndarray) -> None:
    """能量守恒：R+T+A=1。"""
    tmm = spectrum(c2, web_grid)  # type: ignore[arg-type]
    for r, t, a in zip(
        tmm.reflectance, tmm.transmittance, tmm.absorptance, strict=True
    ):
        assert r + t + a == pytest.approx(1.0, abs=1e-9)


def test_tmm_requires_resolve_for_material() -> None:
    """含材料层算例（C4）不传 resolve → ValueError。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    grid = np.linspace(400.0, 1000.0, 3)
    with pytest.raises(ValueError):
        spectrum(by_id["C4"], grid)


def test_tmm_material_layer_with_resolve() -> None:
    """C4 材料层 + resolve 解析器 → 光谱可计算。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    grid = np.linspace(400.0, 1000.0, 3)

    def resolve(name: str, wl: float) -> complex:
        return 1.5 + 0.01j

    result = spectrum(by_id["C4"], grid, resolve=resolve)
    for r, t, a in zip(
        result.reflectance, result.transmittance, result.absorptance, strict=True
    ):
        assert r + t + a == pytest.approx(1.0, abs=1e-9)


def test_config_hash_stable_and_sensitive() -> None:
    """config_hash：同配置稳定；改配置变哈希。"""
    from app.verification.common import CaseConfig

    cfg_a = CaseConfig()
    cfg_b = CaseConfig()
    cfg_c = CaseConfig(angle_deg=30.0)
    assert config_hash(cfg_a) == config_hash(cfg_b)
    assert config_hash(cfg_a) != config_hash(cfg_c)


def test_template_csv_has_header_and_rows() -> None:
    """模板含表头与算例网格行数。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    csv_text = template_csv(by_id["C2"])
    lines = csv_text.splitlines()
    assert lines[0] == CSV_HEADER
    assert len(lines) == by_id["C2"].config.sample_points + 1


def test_openfilters_load_ok(tmp_path: Path) -> None:
    """正常 CSV：加载成功，波长与网格一致，无重采样标记。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    case = by_id["C2"]
    grid = np.linspace(400.0, 1000.0, 7)
    prefix = f"{case.case_id}__{config_hash(case.config)}__spectrum.csv"
    lines = [CSV_HEADER, *(f"{wl:.3f},0.03,0.95,0.02" for wl in grid)]
    (tmp_path / prefix).write_text("\n".join(lines), encoding="utf-8")

    result, mark = load(case, tmp_path, web_grid=grid)
    assert mark == ""
    assert len(result.wavelengths_nm) == 7
    assert result.reflectance[0] == pytest.approx(0.03, abs=1e-9)


def test_openfilters_load_resample(tmp_path: Path) -> None:
    """网格不一致 → 重采样并带标记。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    case = by_id["C2"]
    prefix = f"{case.case_id}__{config_hash(case.config)}__spectrum.csv"
    lines = [CSV_HEADER, *(f"{wl:.3f},0.05,0.9,0.05" for wl in (400.0, 700.0, 1000.0))]
    (tmp_path / prefix).write_text("\n".join(lines), encoding="utf-8")

    web_grid = np.linspace(400.0, 1000.0, 5)
    result, mark = load(case, tmp_path, web_grid=web_grid)
    assert mark == "已按网页网格重采样"
    assert len(result.wavelengths_nm) == 5


def test_openfilters_load_missing(tmp_path: Path) -> None:
    """文件缺失 → ReferenceUnavailable。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    with pytest.raises(ReferenceUnavailable):
        load(by_id["C2"], tmp_path)


def test_openfilters_load_bad_format(tmp_path: Path) -> None:
    """格式错误（空文件/缺列）→ ReferenceUnavailable。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    case = by_id["C2"]
    prefix = f"{case.case_id}__{config_hash(case.config)}__spectrum.csv"
    (tmp_path / prefix).write_text("wavelength_nm,R,T\n400,0.1,0.8\n", encoding="utf-8")
    with pytest.raises(ReferenceUnavailable):
        load(case, tmp_path)
