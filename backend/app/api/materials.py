"""材料库 API 路由。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.services import material_service

router = APIRouter(prefix="/api/materials", tags=["材料库"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[schemas.MaterialOut])
def list_materials(
    db: DbSession,
    keyword: str | None = None,
    category: str | None = None,
) -> list[schemas.MaterialOut]:
    """材料列表/检索（含光学数据）。"""
    materials = material_service.list_materials(db, keyword, category)
    return [
        material_service.to_out(m, material_service.get_optical(db, m.id))
        for m in materials
    ]


@router.get("/import/template")
def import_template() -> Response:
    """下载 CSV 导入模板。"""
    return Response(
        content=material_service.CSV_TEMPLATE,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="optical_template.csv"'
        },
    )


@router.post("/import", response_model=schemas.ImportReport)
def import_csv(
    db: DbSession,
    payload: schemas.MaterialImportRequest,
) -> schemas.ImportReport:
    """按 CSV 导入光学常数并新建材料（热参数待补全）。"""
    return material_service.import_csv(db, payload)


@router.get("/{material_id}", response_model=schemas.MaterialOut)
def get_material(
    db: DbSession,
    material_id: str,
) -> schemas.MaterialOut:
    """材料详情（含光学数据）。"""
    material = material_service.get_or_404(db, material_id)
    return material_service.to_out(
        material, material_service.get_optical(db, material_id)
    )


@router.post("", response_model=schemas.MaterialOut, status_code=201)
def create_material(
    db: DbSession,
    payload: schemas.MaterialCreate,
) -> schemas.MaterialOut:
    """新增材料。"""
    material = material_service.create_material(db, payload)
    return material_service.to_out(
        material, material_service.get_optical(db, material.id)
    )


@router.put("/{material_id}", response_model=schemas.MaterialOut)
def update_material(
    db: DbSession,
    material_id: str,
    payload: schemas.MaterialUpdate,
) -> schemas.MaterialOut:
    """编辑材料。"""
    material = material_service.update_material(db, material_id, payload)
    return material_service.to_out(
        material, material_service.get_optical(db, material.id)
    )


@router.delete("/{material_id}", status_code=204)
def delete_material(
    db: DbSession,
    material_id: str,
) -> Response:
    """删除材料（内置/被引用材料禁止删除）。"""
    material_service.delete_material(db, material_id)
    return Response(status_code=204)
