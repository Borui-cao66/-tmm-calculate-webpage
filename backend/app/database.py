"""SQLite 连接与会话管理。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DB_PATH

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sqlalchemy.engine import Engine


class Base(DeclarativeBase):
    """ORM 声明基类。"""


def _make_engine() -> Engine:
    """创建 SQLite 引擎；Windows 路径经 URL.create 正确转义。"""
    url = URL.create("sqlite", database=str(DB_PATH))
    return create_engine(url, connect_args={"check_same_thread": False})


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI 依赖：提供请求级数据库会话。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """建表；导入模型模块以确保全部模型注册到 Base.metadata。"""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
