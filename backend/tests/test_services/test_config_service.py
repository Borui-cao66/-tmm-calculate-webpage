"""app_config 配置读写封装测试。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.services.config_service import get_config, set_config

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def test_set_and_get_scalar(db_session: Session) -> None:
    """写入与读取标量配置往返一致。"""
    set_config(db_session, "sample_points", 500)
    assert get_config(db_session, "sample_points") == 500


def test_set_and_get_struct(db_session: Session) -> None:
    """写入与读取复合结构（JSON 对象/数组）往返一致。"""
    payload = {"min": 300.0, "max": 25000.0, "points": 300}
    set_config(db_session, "wavelength", payload)
    assert get_config(db_session, "wavelength") == payload


def test_get_missing_returns_default(db_session: Session) -> None:
    """键不存在时返回默认值。"""
    assert get_config(db_session, "missing_key", 123) == 123


def test_get_missing_returns_none(db_session: Session) -> None:
    """键不存在且无默认值时返回 None。"""
    assert get_config(db_session, "missing_key") is None


def test_update_existing_key(db_session: Session) -> None:
    """重复写入同一键会更新而不是新增。"""
    set_config(db_session, "model", "deepseek-chat")
    set_config(db_session, "model", "deepseek-reasoner")
    assert get_config(db_session, "model") == "deepseek-reasoner"
