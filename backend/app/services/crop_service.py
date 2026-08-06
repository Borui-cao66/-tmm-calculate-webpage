"""作物库服务（M5）：CRUD + 光合需求谱读写。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import uuid4

from app.errors import CROP_NOT_FOUND, AppError
from app.models import Crop, CropSpectrum
from app.schemas import CropCreate, CropOut, CropUpdate, SpectrumPointOut

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def list_crops(db: Session, keyword: str | None = None) -> list[Crop]:
    """作物列表：按名称关键字过滤，按创建时间倒序。"""
    query = db.query(Crop)
    if keyword:
        query = query.filter(Crop.name.like(f"%{keyword}%"))
    return query.order_by(Crop.created_at.desc()).all()


def get_or_404(db: Session, crop_id: str) -> Crop:
    """按 id 取作物，不存在抛 CROP_NOT_FOUND。"""
    crop = db.get(Crop, crop_id)
    if crop is None:
        raise AppError(CROP_NOT_FOUND, "作物不存在", {"crop_id": crop_id})
    return crop


def get_spectrum(db: Session, crop_id: str) -> list[SpectrumPointOut]:
    """读取作物光合需求谱（按波长升序）。"""
    points = (
        db.query(CropSpectrum)
        .filter(CropSpectrum.crop_id == crop_id)
        .order_by(CropSpectrum.wavelength_nm)
        .all()
    )
    return [
        SpectrumPointOut(wavelength_nm=p.wavelength_nm, weight=p.weight)
        for p in points
    ]


def to_out(db: Session, crop: Crop) -> CropOut:
    """ORM 作物 → 输出模型（含需求谱）。"""
    return CropOut(
        id=crop.id,
        name=crop.name,
        opt_temp_min=crop.opt_temp_min,
        opt_temp_max=crop.opt_temp_max,
        humidity_min=crop.humidity_min,
        humidity_max=crop.humidity_max,
        light_preference=crop.light_preference,
        source=crop.source,
        note=crop.note,
        spectrum=get_spectrum(db, crop.id),
    )


def create_crop(db: Session, data: CropCreate) -> Crop:
    """新增作物（含需求谱，事务）。"""
    crop_id = uuid4().hex
    crop = Crop(
        id=crop_id,
        name=data.name,
        opt_temp_min=data.opt_temp_min,
        opt_temp_max=data.opt_temp_max,
        humidity_min=data.humidity_min,
        humidity_max=data.humidity_max,
        light_preference=data.light_preference,
        source=data.source,
        note=data.note,
    )
    db.add(crop)
    _replace_spectrum(db, crop_id, data.spectrum)
    db.commit()
    db.refresh(crop)
    return crop


def update_crop(db: Session, crop_id: str, data: CropUpdate) -> Crop:
    """编辑作物：仅更新提供的字段；spectrum 提供时整体替换。"""
    crop = get_or_404(db, crop_id)
    updates = data.model_dump(exclude_unset=True)
    spectrum = updates.pop("spectrum", None)
    for field, value in updates.items():
        setattr(crop, field, value)
    if spectrum is not None:
        _replace_spectrum(db, crop_id, spectrum)
    db.commit()
    db.refresh(crop)
    return crop


def delete_crop(db: Session, crop_id: str) -> None:
    """删除作物（含其需求谱）。"""
    crop = get_or_404(db, crop_id)
    db.query(CropSpectrum).filter(CropSpectrum.crop_id == crop_id).delete()
    db.delete(crop)
    db.commit()


def _replace_spectrum(db: Session, crop_id: str, points: list[Any]) -> None:
    """整体替换作物需求谱（先清空再写入）。

    兼容 Pydantic 模型实例与 dict 两种输入。
    """
    db.query(CropSpectrum).filter(CropSpectrum.crop_id == crop_id).delete()
    for point in points:
        if isinstance(point, dict):
            wavelength = point["wavelength_nm"]
            weight = point["weight"]
        else:
            wavelength = point.wavelength_nm
            weight = point.weight
        db.add(
            CropSpectrum(
                crop_id=crop_id,
                wavelength_nm=wavelength,
                weight=weight,
            )
        )
