"""统一异常体系：AppError 与 FastAPI 全局异常处理器。

错误码约定见 detailed-design §8。
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

if TYPE_CHECKING:
    from fastapi import FastAPI, Request

logger = logging.getLogger(__name__)

# ---- 错误码与默认 HTTP 状态 --------------------------------------------------
VALIDATION_ERROR = "VALIDATION_ERROR"  # 422
MATERIAL_NOT_FOUND = "MATERIAL_NOT_FOUND"  # 404
CROP_NOT_FOUND = "CROP_NOT_FOUND"  # 404
RECORD_NOT_FOUND = "RECORD_NOT_FOUND"  # 404
REPORT_NOT_FOUND = "REPORT_NOT_FOUND"  # 404
REPORT_FAILED = "REPORT_FAILED"  # 500
MATERIAL_IN_USE = "MATERIAL_IN_USE"  # 409
OPTICAL_DATA_INSUFFICIENT = "OPTICAL_DATA_INSUFFICIENT"  # 400
WAVELENGTH_OUT_OF_RANGE = "WAVELENGTH_OUT_OF_RANGE"  # 422
CALCULATION_FAILED = "CALCULATION_FAILED"  # 422
AI_KEY_MISSING = "AI_KEY_MISSING"  # 400
AI_KEY_INVALID = "AI_KEY_INVALID"  # 401
AI_RATE_LIMIT = "AI_RATE_LIMIT"  # 429
AI_NETWORK = "AI_NETWORK"  # 502
INTERNAL_ERROR = "INTERNAL_ERROR"  # 500


class AppError(Exception):
    """业务异常：携带错误码、中文提示、附加详情与 HTTP 状态码。"""

    def __init__(
        self,
        code: str,
        message: str,
        detail: dict[str, Any] | None = None,
        status_code: int | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.detail: dict[str, Any] = detail if detail is not None else {}
        self.status_code = status_code if status_code is not None else _default_status(code)
        super().__init__(message)


def _default_status(code: str) -> int:
    """按错误码返回默认 HTTP 状态。"""
    mapping = {
        VALIDATION_ERROR: 422,
        MATERIAL_NOT_FOUND: 404,
        CROP_NOT_FOUND: 404,
        RECORD_NOT_FOUND: 404,
        REPORT_NOT_FOUND: 404,
        REPORT_FAILED: 500,
        MATERIAL_IN_USE: 409,
        OPTICAL_DATA_INSUFFICIENT: 400,
        WAVELENGTH_OUT_OF_RANGE: 422,
        CALCULATION_FAILED: 422,
        AI_KEY_MISSING: 400,
        AI_KEY_INVALID: 401,
        AI_RATE_LIMIT: 429,
        AI_NETWORK: 502,
        INTERNAL_ERROR: 500,
    }
    return mapping.get(code, 400)


def _clean_validation_error(error: dict[str, Any]) -> dict[str, Any]:
    """将单条 Pydantic 校验错误转为 JSON 可序列化结构。

    `ctx.error`（如 model_validator 抛出的 ValueError）为异常对象，
    需转为字符串后再返回给前端。
    """
    ctx = error.get("ctx")
    if isinstance(ctx, dict):
        ctx = {
            key: (str(value) if isinstance(value, Exception) else value)
            for key, value in ctx.items()
        }
        error = {**error, "ctx": ctx}
    return error


def register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理器（业务异常 + 兜底异常）。"""

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Pydantic 校验失败统一返回中文提示与错误明细。"""
        return JSONResponse(
            status_code=422,
            content={
                "code": VALIDATION_ERROR,
                "message": "输入参数校验失败",
                "detail": [_clean_validation_error(e) for e in exc.errors()],
            },
        )

    @app.exception_handler(AppError)
    async def _handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "detail": exc.detail},
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("未捕获异常: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"code": INTERNAL_ERROR, "message": "服务器内部错误", "detail": {}},
        )
