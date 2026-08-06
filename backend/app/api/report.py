"""报告生成与下载 API（M7/T7.6）。

POST /api/report                生成报告（PDF/Word × 中英）
GET  /api/report/download/{fn}  下载已生成报告（文件名 URL 编码）
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import schemas
from app.config import REPORTS_DIR
from app.database import get_db
from app.errors import REPORT_NOT_FOUND, AppError
from app.services import report_service

router = APIRouter(prefix="/api/report", tags=["报告"])

DbSession = Annotated[Session, Depends(get_db)]

_MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ),
}


@router.post("", response_model=schemas.ReportOut, status_code=201)
def create_report(
    db: DbSession, payload: schemas.ReportRequest
) -> schemas.ReportOut:
    """生成报告：按记录组装内容、补图表、渲染并落盘。"""
    return report_service.generate_report(db, payload)


@router.get("/download/{filename}")
def download_report(filename: str) -> FileResponse:
    """下载报告；仅允许 reports 目录内的文件名（防目录穿越）。"""
    safe_name = Path(filename).name
    path = REPORTS_DIR / safe_name
    if not path.is_file():
        raise AppError(
            REPORT_NOT_FOUND, "报告文件不存在或已删除", {"filename": filename}
        )
    extension = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    return FileResponse(
        path,
        media_type=_MEDIA_TYPES.get(extension, "application/octet-stream"),
        filename=safe_name,
    )
