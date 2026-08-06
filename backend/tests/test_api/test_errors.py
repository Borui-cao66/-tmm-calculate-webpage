"""统一异常处理器测试。"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import INTERNAL_ERROR, AppError, register_exception_handlers


def _build_client() -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/raise")
    def _raise_app_error() -> None:
        raise AppError("TEST_ERROR", "测试错误", {"field": "x"})

    @app.get("/boom")
    def _raise_unexpected() -> None:
        msg = "boom"
        raise RuntimeError(msg)

    return TestClient(app, raise_server_exceptions=False)


def test_app_error_response() -> None:
    """业务异常返回 {code, message, detail} 与默认 400 状态。"""
    client = _build_client()
    resp = client.get("/raise")
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == "TEST_ERROR"
    assert body["message"] == "测试错误"
    assert body["detail"] == {"field": "x"}


def test_unexpected_error_response() -> None:
    """未捕获异常兜底为 500 INTERNAL_ERROR，不泄露内部信息。"""
    client = _build_client()
    resp = client.get("/boom")
    assert resp.status_code == 500
    body = resp.json()
    assert body["code"] == INTERNAL_ERROR
    assert "boom" not in resp.text
