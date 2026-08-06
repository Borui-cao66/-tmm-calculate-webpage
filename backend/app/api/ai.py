"""AI 分析 API（M6）：一键分析 + 追问对话（DeepSeek）。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.services import ai_service

router = APIRouter(prefix="/api/ai", tags=["AI 分析"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/analyze", response_model=schemas.AiAnalyzeResponse)
def analyze(
    db: DbSession, payload: schemas.AiAnalyzeRequest
) -> schemas.AiAnalyzeResponse:
    """一键分析：压缩计算结果摘要 → DeepSeek → Markdown 文本（含免责声明）。"""
    return schemas.AiAnalyzeResponse(analysis=ai_service.analyze(db, payload))


@router.post("/chat", response_model=schemas.AiChatResponse)
def chat(
    db: DbSession, payload: schemas.AiChatRequest
) -> schemas.AiChatResponse:
    """追问对话：固定注入结果摘要为系统上下文，拼接历史与问题。"""
    return schemas.AiChatResponse(answer=ai_service.chat(db, payload))
