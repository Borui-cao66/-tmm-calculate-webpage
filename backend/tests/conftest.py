"""共享 pytest 夹具。"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  确保全部模型注册
from app.database import Base, get_db
from app.main import app

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sqlalchemy.engine import Engine
    from sqlalchemy.orm import Session


def _memory_engine() -> Engine:
    """内存库引擎：StaticPool 保证跨线程共享同一连接。

    TestClient 请求运行在线程池中，默认内存库每连接独立会导致
    建表连接与请求连接不是同一数据库。
    """
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


@pytest.fixture()
def db_session() -> Iterator[Session]:
    """内存 SQLite 会话（独立引擎），测试隔离。"""
    engine = _memory_engine()
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client() -> Iterator[TestClient]:
    """TestClient：独立内存库 + get_db 依赖覆盖，不污染真实数据库。"""
    test_client, engine = _make_client(seed=False)
    with test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture()
def seeded_client() -> Iterator[TestClient]:
    """TestClient：内存库中预置种子数据（含内置材料/作物）。"""
    test_client, engine = _make_client(seed=True)
    with test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def _make_client(seed: bool) -> tuple[TestClient, Engine]:
    """构造 TestClient 与其内存引擎；seed=True 时先导入种子数据。"""
    from app.services.seed_service import seed_default_data

    engine = _memory_engine()
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    if seed:
        session = session_factory()
        seed_default_data(session)
        session.close()

    def _override_get_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app), engine
