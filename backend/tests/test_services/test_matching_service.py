"""匹配服务测试（M5/T5.5）：匹配权重配置读取。"""

from __future__ import annotations

from app.config import CFG_KEY_MATCH_WEIGHTS
from app.services import config_service
from app.services.matching_service import match_weights


def test_match_weights_default(db_session) -> None:
    """未配置 → 默认 0.5/0.5。"""
    assert match_weights(db_session) == (0.5, 0.5)


def test_match_weights_from_config(db_session) -> None:
    """配置 [0.7, 0.3] → 读取正确且归一化。"""
    config_service.set_config(db_session, CFG_KEY_MATCH_WEIGHTS, [0.7, 0.3])
    assert match_weights(db_session) == (0.7, 0.3)


def test_match_weights_normalized(db_session) -> None:
    """配置 [1.0, 1.0] → 归一化为 0.5/0.5。"""
    config_service.set_config(db_session, CFG_KEY_MATCH_WEIGHTS, [1.0, 1.0])
    assert match_weights(db_session) == (0.5, 0.5)


def test_match_weights_invalid_fallback(db_session) -> None:
    """非法配置（非列表/长度不符/负值/非数）→ 回退默认。"""
    for bad in ([0.7], [0.7, 0.3, 0.0], [0.7, -0.3], ["a", 0.3], "0.5,0.5"):
        config_service.set_config(db_session, CFG_KEY_MATCH_WEIGHTS, bad)
        assert match_weights(db_session) == (0.5, 0.5)
