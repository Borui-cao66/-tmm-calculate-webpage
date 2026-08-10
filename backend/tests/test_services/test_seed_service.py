"""种子数据幂等导入测试。"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from app.models import Crop, Material, MaterialOptical
from app.seed_data import _PE_NK
from app.services.seed_service import seed_default_data

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def test_seed_adds_data(db_session: Session) -> None:
    """首次导入写入全部种子材料与作物。"""
    added = seed_default_data(db_session)
    assert added["materials"] > 0
    assert added["crops"] > 0
    assert db_session.query(Material).count() == added["materials"]
    assert db_session.query(Crop).count() == added["crops"]


def test_seed_idempotent(db_session: Session) -> None:
    """重复导入不产生重复数据。"""
    first = seed_default_data(db_session)
    second = seed_default_data(db_session)
    assert second["materials"] == 0
    assert second["crops"] == 0
    assert db_session.query(Material).count() == first["materials"]
    assert db_session.query(Crop).count() == first["crops"]


def test_seed_material_has_source_and_optical(db_session: Session) -> None:
    """种子材料必须带来源标注与光学常数。"""
    seed_default_data(db_session)
    material = db_session.query(Material).first()
    assert material is not None
    assert material.source
    optical_count = (
        db_session.query(MaterialOptical).filter_by(material_id=material.id).count()
    )
    assert optical_count >= 2


def test_seed_crop_has_required_fields(db_session: Session) -> None:
    """种子作物必须带环境参数与光偏好。"""
    seed_default_data(db_session)
    crop = db_session.query(Crop).first()
    assert crop is not None
    assert crop.opt_temp_min is not None
    assert crop.opt_temp_max is not None
    assert crop.humidity_min is not None
    assert crop.humidity_max is not None
    assert crop.light_preference
    assert crop.source


def test_seed_refreshes_builtin_optical_when_changed(db_session: Session) -> None:
    """内置材料光学数据与种子不一致时自动刷新（旧 PE 数据 → 新物理模型数据）。"""
    seed_default_data(db_session)
    pe = db_session.query(Material).filter_by(name="聚乙烯膜（PE）").first()
    assert pe is not None
    # 模拟旧数据：删除部分波长点并修改 n
    db_session.query(MaterialOptical).filter_by(material_id=pe.id).delete()
    db_session.add(
        MaterialOptical(material_id=pe.id, wavelength_nm=2000.0, n=1.4, k=0.01)
    )
    db_session.commit()

    seed_default_data(db_session)

    points = (
        db_session.query(MaterialOptical)
        .filter_by(material_id=pe.id)
        .order_by(MaterialOptical.wavelength_nm)
        .all()
    )
    assert len(points) == len(_PE_NK)
    for row, point in zip(points, _PE_NK, strict=True):
        assert row.wavelength_nm == pytest.approx(point["wavelength_nm"], abs=1e-9)
        assert row.n == pytest.approx(point["n"], abs=1e-12)
        assert row.k == pytest.approx(point["k"], abs=1e-12)


def test_seed_skips_refresh_when_optical_unchanged(db_session: Session) -> None:
    """光学数据一致时重复导入不重写（保持幂等语义）。"""
    seed_default_data(db_session)
    seed_default_data(db_session)
    # 二次导入后 PE 光学点与种子仍完全一致
    pe = db_session.query(Material).filter_by(name="聚乙烯膜（PE）").first()
    assert pe is not None
    points = (
        db_session.query(MaterialOptical)
        .filter_by(material_id=pe.id)
        .order_by(MaterialOptical.wavelength_nm)
        .all()
    )
    assert len(points) == len(_PE_NK)
