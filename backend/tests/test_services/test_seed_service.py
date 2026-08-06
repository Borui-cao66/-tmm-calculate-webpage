"""种子数据幂等导入测试。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.models import Crop, Material, MaterialOptical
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
