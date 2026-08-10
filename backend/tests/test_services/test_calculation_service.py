"""性能计算编排服务测试：配置解析、校验、全链路、降级链。"""

from __future__ import annotations

import numpy as np
import pytest

from app.config import (
    CFG_KEY_SAMPLE_POINTS,
    DEFAULT_SAMPLE_POINTS,
    DEFAULT_WAVELENGTH_MAX_NM,
    DEFAULT_WAVELENGTH_MIN_NM,
)
from app.errors import (
    MATERIAL_NOT_FOUND,
    OPTICAL_DATA_INSUFFICIENT,
    VALIDATION_ERROR,
    AppError,
)
from app.models import Material, MaterialOptical
from app.schemas import (
    CalculationConfigIn,
    CalculationRequest,
    LayerIn,
    MaterialCreate,
    OpticalPointIn,
)
from app.seed_data import seed_id
from app.services.calculation_service import (
    calculate,
    resolve_calculation_config,
    validate_calculation_request,
)
from app.services.config_service import set_config
from app.services.material_service import create_material
from app.services.seed_service import seed_default_data


@pytest.fixture()
def seeded(db_session):
    """带种子数据的会话。"""
    seed_default_data(db_session)
    return db_session


def _pe_id() -> str:
    return seed_id("material", "聚乙烯膜（PE）")


def _pvc_id() -> str:
    return seed_id("material", "聚氯乙烯膜（PVC）")


# ---- T2.10 配置解析 ------------------------------------------------------------


def test_resolve_config_defaults(db_session) -> None:
    cfg = resolve_calculation_config(db_session, CalculationConfigIn())
    assert cfg["wavelength_min_nm"] == DEFAULT_WAVELENGTH_MIN_NM
    assert cfg["wavelength_max_nm"] == DEFAULT_WAVELENGTH_MAX_NM
    assert cfg["sample_points"] == DEFAULT_SAMPLE_POINTS
    assert cfg["lw_band_min_nm"] == 8000.0
    assert cfg["lw_band_max_nm"] == 14000.0


def test_resolve_config_request_overrides(db_session) -> None:
    cfg = resolve_calculation_config(
        db_session, CalculationConfigIn(sample_points=100, wavelength_min_nm=400.0)
    )
    assert cfg["sample_points"] == 100
    assert cfg["wavelength_min_nm"] == 400.0
    assert cfg["wavelength_max_nm"] == DEFAULT_WAVELENGTH_MAX_NM


def test_resolve_config_db_override(db_session) -> None:
    """app_config 覆盖默认值；请求显式值优先于 app_config。"""
    set_config(db_session, CFG_KEY_SAMPLE_POINTS, 500)
    cfg = resolve_calculation_config(db_session, CalculationConfigIn())
    assert cfg["sample_points"] == 500
    cfg2 = resolve_calculation_config(
        db_session, CalculationConfigIn(sample_points=100)
    )
    assert cfg2["sample_points"] == 100


def test_resolve_config_invalid_range(db_session) -> None:
    with pytest.raises(AppError) as exc:
        resolve_calculation_config(
            db_session,
            CalculationConfigIn(wavelength_min_nm=2000.0, wavelength_max_nm=1000.0),
        )
    assert exc.value.code == VALIDATION_ERROR


# ---- T2.11 校验 ----------------------------------------------------------------


def test_validate_request_valid(seeded) -> None:
    request = CalculationRequest(
        layers=[LayerIn(material_id=_pe_id(), thickness=100.0, unit="μm")]
    )
    validate_calculation_request(seeded, request)  # 不抛异常


def test_validate_material_not_found(seeded) -> None:
    request = CalculationRequest(
        layers=[LayerIn(material_id="不存在的材料", thickness=1.0)]
    )
    with pytest.raises(AppError) as exc:
        validate_calculation_request(seeded, request)
    assert exc.value.code == MATERIAL_NOT_FOUND


def test_validate_insufficient_optical_data(db_session) -> None:
    db_session.add(Material(id="m-no-optical", name="光学数据不足材料", category="膜材"))
    db_session.add(
        MaterialOptical(material_id="m-no-optical", wavelength_nm=500.0, n=1.5, k=0.0)
    )
    db_session.commit()
    request = CalculationRequest(
        layers=[LayerIn(material_id="m-no-optical", thickness=1.0)]
    )
    with pytest.raises(AppError) as exc:
        validate_calculation_request(db_session, request)
    assert exc.value.code == OPTICAL_DATA_INSUFFICIENT


# ---- T2.10 全链路 --------------------------------------------------------------


def test_calculate_full_pipeline(seeded) -> None:
    """正常用例：全链路输出完整，热性能手算核对，光谱长度正确。"""
    request = CalculationRequest(
        layers=[
            LayerIn(material_id=_pe_id(), thickness=100.0, unit="μm"),
            LayerIn(material_id=_pvc_id(), thickness=200.0, unit="μm"),
        ],
        config=CalculationConfigIn(
            sample_points=60, wavelength_min_nm=400.0, wavelength_max_nm=10000.0
        ),
    )
    result = calculate(seeded, request)

    # 热性能：手算核对（PE 100μm + PVC 200μm）
    assert result.thermal.total_thickness_um == pytest.approx(300.0, abs=1e-9)
    assert result.thermal.density == pytest.approx((100 * 920 + 200 * 1380) / 300, abs=1e-3)
    assert result.thermal.specific_heat == pytest.approx((100 * 2300 + 200 * 1000) / 300, abs=1e-3)
    k_expected = 1.0 / ((100 / 0.33 + 200 / 0.16) / 300)
    assert result.thermal.thermal_conductivity == pytest.approx(k_expected, abs=1e-4)
    assert len(result.thermal.layer_details) == 2

    # 光学
    assert len(result.optical.wavelengths_nm) == 60
    assert len(result.optical.transmittance) == 60
    assert result.optical.wavelengths_nm[0] == pytest.approx(400.0)
    assert result.optical.wavelengths_nm[-1] == pytest.approx(10000.0)

    # 长波 / PAR / 分段
    assert 0.0 <= result.longwave.emissivity <= 1.0
    assert result.longwave.emissivity == pytest.approx(result.longwave.absorptivity)
    assert 0.0 <= result.par.t_par <= 1.0
    assert 0.0 <= result.par.t_par_w <= 1.0
    assert result.spectral_summary.uv_mean_t is None  # 400~10000 无紫外段
    assert result.spectral_summary.visible_mean_t is not None
    assert result.spectral_summary.longwave_mean_t is not None

    # 数据范围恰好覆盖 → 无外推降级；但 100µm/200µm 厚膜 d/λ>2 → 按非相干处理
    assert result.degraded.triggered is True
    assert any(e.algorithm == "incoherent" for e in result.degraded.events)
    assert not any(e.algorithm == "extrapolation" for e in result.degraded.events)


def test_calculate_energy_conservation(seeded) -> None:
    """全光谱每个波长满足 R+T+A=1（±1e-5）且值域合法。"""
    request = CalculationRequest(
        layers=[
            LayerIn(material_id=_pe_id(), thickness=150.0, unit="nm"),
            LayerIn(material_id=_pvc_id(), thickness=200.0, unit="nm"),
        ],
        config=CalculationConfigIn(
            sample_points=40, wavelength_min_nm=400.0, wavelength_max_nm=10000.0
        ),
    )
    result = calculate(seeded, request)
    for r, t, a in zip(
        result.optical.reflectance,
        result.optical.transmittance,
        result.optical.absorptance,
        strict=True,
    ):
        assert 0.0 - 1e-9 <= r <= 1.0 + 1e-9
        assert 0.0 - 1e-9 <= t <= 1.0 + 1e-9
        assert r + t + a == pytest.approx(1.0, abs=1e-5)


def test_calculate_log_grid(seeded) -> None:
    """对数网格：点数与端点正确。"""
    request = CalculationRequest(
        layers=[LayerIn(material_id=_pe_id(), thickness=100.0, unit="μm")],
        config=CalculationConfigIn(
            grid_type="log",
            sample_points=30,
            wavelength_min_nm=400.0,
            wavelength_max_nm=10000.0,
        ),
    )
    result = calculate(seeded, request)
    assert len(result.optical.wavelengths_nm) == 30
    assert result.optical.wavelengths_nm[0] == pytest.approx(400.0)
    assert result.optical.wavelengths_nm[-1] == pytest.approx(10000.0)


def test_degradation_chain_pathological(seeded) -> None:
    """病态用例（高 k 厚层）：单程透过率低于阈值 → 按非相干处理，结果有限且守恒。"""
    mat = create_material(
        seeded,
        MaterialCreate(
            name="强吸收测试膜",
            category="膜材",
            density=1000.0,
            thermal_conductivity=0.3,
            specific_heat=1500.0,
            source="测试数据",
            optical=[
                OpticalPointIn(wavelength_nm=400.0, n=1.5, k=2.0),
                OpticalPointIn(wavelength_nm=600.0, n=1.5, k=2.0),
                OpticalPointIn(wavelength_nm=800.0, n=1.5, k=2.0),
            ],
        ),
    )
    request = CalculationRequest(
        layers=[LayerIn(material_id=mat.id, thickness=300_000.0, unit="nm")],
        config=CalculationConfigIn(
            sample_points=10, wavelength_min_nm=500.0, wavelength_max_nm=700.0
        ),
    )
    result = calculate(seeded, request)
    assert result.degraded.triggered is True
    algorithms = {e.algorithm for e in result.degraded.events}
    assert "incoherent" in algorithms
    assert "smatrix" not in algorithms
    for r, t, a in zip(
        result.optical.reflectance,
        result.optical.transmittance,
        result.optical.absorptance,
        strict=True,
    ):
        assert np.isfinite(r) and np.isfinite(t) and np.isfinite(a)
        assert r + t + a == pytest.approx(1.0, abs=1e-5)
        assert 0.0 <= r <= 1.0


def test_calculate_extrapolation_warning(seeded) -> None:
    """光学数据未覆盖全区间 → 降级记录外推事件，仍可完成计算。

    PE 数据已覆盖默认全网格（300~25000nm），改用数据范围受限的 PVC
    （400~19942nm）验证外推警告。
    """
    request = CalculationRequest(
        layers=[LayerIn(material_id=_pvc_id(), thickness=100.0, unit="μm")],
        config=CalculationConfigIn(
            sample_points=30, wavelength_min_nm=300.0, wavelength_max_nm=25000.0
        ),
    )
    result = calculate(seeded, request)
    assert result.degraded.triggered is True
    assert any(e.algorithm == "extrapolation" for e in result.degraded.events)
