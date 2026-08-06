"""性能计算 API（M2）：执行计算 / 仅校验结构。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import CalculationRequest, CalculationResult
from app.services.calculation_service import calculate, validate_calculation_request

router = APIRouter(prefix="/api/calculation", tags=["calculation"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=CalculationResult)
def run_calculation(request: CalculationRequest, db: DbSession) -> CalculationResult:
    """执行性能计算（不入库）。"""
    return calculate(db, request)


@router.post("/validate")
def validate_calculation(
    request: CalculationRequest, db: DbSession
) -> dict[str, bool]:
    """仅校验层结构与配置（不执行计算），供前端实时提示。"""
    validate_calculation_request(db, request)
    return {"valid": True}
