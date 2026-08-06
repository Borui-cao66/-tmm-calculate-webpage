"""app_config 表读写封装：配置键值以 JSON 序列化存储。"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from app.models import AppConfig

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def get_config(db: Session, key: str, default: Any = None) -> Any:
    """读取配置值（JSON 反序列化）；键不存在返回 default。"""
    row = db.get(AppConfig, key)
    if row is None:
        return default
    return json.loads(row.value)


def set_config(db: Session, key: str, value: Any) -> None:
    """写入配置值（JSON 序列化）；键已存在则更新，并立即提交。"""
    payload = json.dumps(value, ensure_ascii=False)
    row = db.get(AppConfig, key)
    if row is None:
        db.add(AppConfig(key=key, value=payload))
    else:
        row.value = payload
    db.commit()
