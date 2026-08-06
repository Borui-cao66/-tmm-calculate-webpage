"""作物匹配 API（M5）：POST /api/match。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.services import matching_service

router = APIRouter(prefix="/api/match", tags=["作物匹配"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=schemas.MatchResponse)
def match_crops(
    db: DbSession, payload: schemas.MatchRequest
) -> schemas.MatchResponse:
    """执行作物匹配：计算光谱后对全部作物评分（含三级兜底），按综合分降序。"""
    return matching_service.match_crops(db, payload)
