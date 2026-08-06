"""作物库 API（M5）：CRUD + 光合需求谱。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.services import crop_service

router = APIRouter(prefix="/api/crops", tags=["作物库"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[schemas.CropOut])
def list_crops(
    db: DbSession,
    keyword: str | None = None,
) -> list[schemas.CropOut]:
    """作物列表（含需求谱），支持按名称关键字过滤。"""
    crops = crop_service.list_crops(db, keyword)
    return [crop_service.to_out(db, crop) for crop in crops]


@router.post("", response_model=schemas.CropOut, status_code=201)
def create_crop(db: DbSession, payload: schemas.CropCreate) -> schemas.CropOut:
    """新增作物（可含自定义光合需求谱）。"""
    crop = crop_service.create_crop(db, payload)
    return crop_service.to_out(db, crop)


@router.get("/{crop_id}", response_model=schemas.CropOut)
def get_crop(db: DbSession, crop_id: str) -> schemas.CropOut:
    """作物详情（含需求谱）。"""
    return crop_service.to_out(db, crop_service.get_or_404(db, crop_id))


@router.put("/{crop_id}", response_model=schemas.CropOut)
def update_crop(
    db: DbSession,
    crop_id: str,
    payload: schemas.CropUpdate,
) -> schemas.CropOut:
    """编辑作物；spectrum 提供时整体替换需求谱。"""
    crop = crop_service.update_crop(db, crop_id, payload)
    return crop_service.to_out(db, crop)


@router.delete("/{crop_id}", status_code=204)
def delete_crop(db: DbSession, crop_id: str) -> None:
    """删除作物（含其需求谱）。"""
    crop_service.delete_crop(db, crop_id)
