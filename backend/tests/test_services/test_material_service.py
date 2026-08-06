"""材料库服务层测试。"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from app.errors import AppError
from app.models import CalculationRecord, Material, MaterialOptical, RecordLayer
from app.schemas import (
    ImportFailure,
    MaterialCreate,
    MaterialUpdate,
    OpticalPointIn,
)
from app.services import material_service
from app.services.seed_service import seed_default_data

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _make_create(name: str = "测试膜") -> MaterialCreate:
    return MaterialCreate(
        name=name,
        category="膜材",
        density=1000.0,
        thermal_conductivity=0.3,
        specific_heat=2000.0,
        source="测试来源",
        optical=[
            OpticalPointIn(wavelength_nm=800.0, n=1.5, k=0.001),
            OpticalPointIn(wavelength_nm=400.0, n=1.6, k=0.0001),
            OpticalPointIn(wavelength_nm=550.0, n=1.55, k=0.0005),
        ],
    )


def test_create_material_sorts_optical(db_session: Session) -> None:
    """光学数据按波长升序保存。"""
    material = material_service.create_material(db_session, _make_create())
    optical = material_service.get_optical(db_session, material.id)
    wavelengths = [o.wavelength_nm for o in optical]
    assert wavelengths == sorted(wavelengths)
    assert len(wavelengths) == 3
    assert material.builtin is False


def test_update_partial_fields(db_session: Session) -> None:
    """编辑仅更新提供的字段，未提供字段保持不变。"""
    material = material_service.create_material(db_session, _make_create())
    updated = material_service.update_material(
        db_session,
        material.id,
        MaterialUpdate(name="改名膜"),
    )
    assert updated.name == "改名膜"
    assert updated.density == 1000.0
    assert updated.thermal_conductivity == 0.3


def test_update_replace_optical(db_session: Session) -> None:
    """编辑时提供 optical 则整体替换。"""
    material = material_service.create_material(db_session, _make_create())
    new_points = [
        OpticalPointIn(wavelength_nm=500.0, n=1.4, k=0.01),
        OpticalPointIn(wavelength_nm=700.0, n=1.45, k=0.005),
    ]
    material_service.update_material(
        db_session, material.id, MaterialUpdate(optical=new_points)
    )
    optical = material_service.get_optical(db_session, material.id)
    assert [o.wavelength_nm for o in optical] == [500.0, 700.0]


def test_get_or_404_raises(db_session: Session) -> None:
    with pytest.raises(AppError) as exc_info:
        material_service.get_or_404(db_session, "not-exist")
    assert exc_info.value.code == "MATERIAL_NOT_FOUND"


def test_delete_custom_material(db_session: Session) -> None:
    material = material_service.create_material(db_session, _make_create())
    material_service.delete_material(db_session, material.id)
    assert db_session.get(Material, material.id) is None
    assert db_session.query(MaterialOptical).count() == 0


def test_delete_builtin_rejected(db_session: Session) -> None:
    seed_default_data(db_session)
    builtin = db_session.query(Material).filter_by(builtin=True).first()
    assert builtin is not None
    with pytest.raises(AppError) as exc_info:
        material_service.delete_material(db_session, builtin.id)
    assert exc_info.value.code == "MATERIAL_IN_USE"
    assert "内置材料" in exc_info.value.message


def test_delete_referenced_rejected(db_session: Session) -> None:
    material = material_service.create_material(db_session, _make_create())
    record = CalculationRecord(id="rec-1", name="案例1")
    db_session.add(record)
    db_session.add(
        RecordLayer(record_id="rec-1", layer_index=0, material_id=material.id, thickness=100.0)
    )
    db_session.commit()
    with pytest.raises(AppError) as exc_info:
        material_service.delete_material(db_session, material.id)
    assert exc_info.value.code == "MATERIAL_IN_USE"
    assert "引用" in exc_info.value.message


def test_list_materials_keyword_and_category(db_session: Session) -> None:
    material_service.create_material(db_session, _make_create("PE 膜"))
    material_service.create_material(db_session, _make_create("PVC 膜"))
    matched = material_service.list_materials(db_session, keyword="PE")
    assert [m.name for m in matched] == ["PE 膜"]
    all_mats = material_service.list_materials(db_session)
    assert len(all_mats) == 2


def test_parse_csv_valid(db_session: Session) -> None:
    points, failures = material_service.parse_csv_points(
        "wavelength_nm,n,k\n400,1.5,0.001\n550,1.6,0.002\n"
    )
    assert len(points) == 2
    assert points[0].wavelength_nm == 400.0
    assert failures == []


def test_parse_csv_alias_header(db_session: Session) -> None:
    points, failures = material_service.parse_csv_points(
        "λ(nm),n,k\n600,1.5,0.01\n"
    )
    assert len(points) == 1
    assert points[0].wavelength_nm == 600.0
    assert failures == []


def test_parse_csv_skips_bad_rows(db_session: Session) -> None:
    points, failures = material_service.parse_csv_points(
        "wavelength_nm,n,k\n400,1.5,0.001\nbad,1.5,0.001\n550,1.6,0.002\n600,1.6,-1\n"
    )
    assert len(points) == 2
    assert len(failures) == 2
    assert all(isinstance(f, ImportFailure) and f.line > 0 for f in failures)


def test_parse_csv_unrecognized_header_raises(db_session: Session) -> None:
    with pytest.raises(AppError):
        material_service.parse_csv_points("a,b,c\n1,2,3\n")


def test_import_csv_creates_material(db_session: Session) -> None:
    from app.schemas import MaterialImportRequest

    report = material_service.import_csv(
        db_session,
        MaterialImportRequest(
            name="CSV膜",
            csv="wavelength_nm,n,k\n400,1.5,0.001\n550,1.6,0.002\nbad,1.6,0.002\n",
        ),
    )
    assert report.imported == 2
    assert report.failed == 1
    assert report.failures[0].line == 4
    material = db_session.get(Material, report.material_id)
    assert material is not None
    assert material.density is None  # 热参数待补全
    assert "CSV" in material.source


def test_import_csv_dedupes_wavelength(db_session: Session) -> None:
    from app.schemas import MaterialImportRequest

    report = material_service.import_csv(
        db_session,
        MaterialImportRequest(
            name="去重膜",
            csv="wavelength_nm,n,k\n400,1.5,0.001\n400,1.9,0.002\n",
        ),
    )
    assert report.imported == 1
    optical = material_service.get_optical(db_session, report.material_id)
    assert len(optical) == 1
