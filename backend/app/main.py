"""FastAPI 应用入口。

M0 阶段提供最小可启动应用；后续模块的路由由各模块在 main.py 中注册。
"""

from __future__ import annotations

import contextlib
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import config
from app.api import ai as ai_api
from app.api import calculation as calculation_api
from app.api import charts as charts_api
from app.api import config_api
from app.api import crops as crops_api
from app.api import matching as matching_api
from app.api import materials as materials_api
from app.api import records as records_api
from app.api import report as report_api
from app.database import SessionLocal, init_db
from app.errors import register_exception_handlers
from app.logging_setup import setup_logging
from app.services.seed_service import seed_default_data

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from starlette.responses import Response
    from starlette.types import Scope

setup_logging()


class NoCacheStaticFiles(StaticFiles):
    """静态文件响应附加 no-cache，避免浏览器缓存旧图表/旧前端资源。"""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        # 覆盖而非追加，避免 Cache-Control 头重复
        with contextlib.suppress(KeyError):
            del response.headers["Cache-Control"]
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response

# 图表/报告静态目录：启动时确保存在（StaticFiles 挂载要求目录已存在）
config.CHARTS_DIR.mkdir(parents=True, exist_ok=True)
config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# 前端静态目录（M8）
FRONTEND_DIR = config.APP_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """启动初始化：建表 + 幂等导入内置材料/作物（本地单机开箱即用）。"""
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    db = SessionLocal()
    try:
        seed_default_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="以tmm算法为核心的复合薄膜性能计算网页",
    description="面向农业温室/大棚覆盖膜的多层复合薄膜性能计算平台",
    version="1.0.0",
    lifespan=lifespan,
)
register_exception_handlers(app)


@app.get("/api/health")
def health() -> dict[str, str]:
    """健康检查接口。"""
    return {"status": "ok", "data_dir": str(config.DATA_DIR)}


app.include_router(materials_api.router)
app.include_router(calculation_api.router)
app.include_router(charts_api.router)
app.include_router(records_api.router)
app.include_router(config_api.router)
app.include_router(ai_api.router)
app.include_router(crops_api.router)
app.include_router(matching_api.router)
app.include_router(report_api.router)
app.mount(
    "/api/charts/files",
    NoCacheStaticFiles(directory=config.CHARTS_DIR),
    name="chart-files",
)
# M8 前端：单页界面（html=True 支持 / 直接返回 index.html）
app.mount(
    "/",
    NoCacheStaticFiles(directory=FRONTEND_DIR, html=True),
    name="frontend",
)
