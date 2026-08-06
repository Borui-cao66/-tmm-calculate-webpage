"""AI 服务测试（M6/T6.1~T6.2）：密钥加解密、调用封装与错误映射。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)

from app.config import CFG_KEY_AI_API_KEY
from app.errors import AI_KEY_INVALID, AI_NETWORK, AI_RATE_LIMIT, AppError
from app.security import mask_secret
from app.services import ai_service, config_service

_PLAIN = "sk-abcdefghijklmnopqrstuvwxyz123456"


def test_set_get_roundtrip(db_session) -> None:
    """加密落库后可解密还原（往返一致）。"""
    assert ai_service.get_api_key(db_session) is None
    ai_service.set_api_key(db_session, _PLAIN)
    assert ai_service.get_api_key(db_session) == _PLAIN


def test_plaintext_not_stored(db_session) -> None:
    """库中保存的是密文，非明文（T6.1 验收）。"""
    ai_service.set_api_key(db_session, _PLAIN)
    stored = config_service.get_config(db_session, CFG_KEY_AI_API_KEY)
    assert isinstance(stored, str)
    assert stored != _PLAIN
    assert _PLAIN not in stored


def test_status_masked(db_session) -> None:
    """状态仅含掩码，不含明文。"""
    ai_service.set_api_key(db_session, _PLAIN)
    status = ai_service.api_key_status(db_session)
    assert status["configured"] is True
    assert status["mask"] == mask_secret(_PLAIN)
    assert _PLAIN not in str(status)


def test_status_unconfigured(db_session) -> None:
    """未配置 → configured=False、mask 为空。"""
    status = ai_service.api_key_status(db_session)
    assert status == {"configured": False, "mask": ""}


def test_require_api_key_missing(db_session) -> None:
    """未配置密钥 → AI_KEY_MISSING。"""
    with pytest.raises(AppError) as exc:
        ai_service.require_api_key(db_session)
    assert exc.value.code == "AI_KEY_MISSING"


# ---- T6.2 调用封装 ----


def _mock_client(content: str | None = "分析文本") -> MagicMock:
    client = MagicMock()
    if isinstance(content, Exception):
        client.chat.completions.create.side_effect = content
    else:
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
        )
    return client


def test_chat_completion_success() -> None:
    """mock 成功：返回助手文本；消息与模型透传。"""
    client = _mock_client("这是分析结果")
    text = ai_service.chat_completion(
        [{"role": "user", "content": "hi"}],
        api_key=_PLAIN,
        client=client,
        model="deepseek-chat",
    )
    assert text == "这是分析结果"
    client.chat.completions.create.assert_called_once_with(
        model="deepseek-chat",
        messages=[{"role": "user", "content": "hi"}],
    )


def _status_response(status_code: int) -> SimpleNamespace:
    return SimpleNamespace(
        status_code=status_code, request=SimpleNamespace(), headers={}
    )


def test_chat_completion_auth_error() -> None:
    """401 → AI_KEY_INVALID。"""
    exc = AuthenticationError("invalid key", response=_status_response(401), body=None)
    with pytest.raises(AppError) as caught:
        ai_service.chat_completion([], api_key=_PLAIN, client=_mock_client(exc))
    assert caught.value.code == AI_KEY_INVALID


def test_chat_completion_rate_limit() -> None:
    """429 → AI_RATE_LIMIT。"""
    exc = RateLimitError("rate limited", response=_status_response(429), body=None)
    with pytest.raises(AppError) as caught:
        ai_service.chat_completion([], api_key=_PLAIN, client=_mock_client(exc))
    assert caught.value.code == AI_RATE_LIMIT


def test_chat_completion_network_and_timeout() -> None:
    """连接错误与超时 → AI_NETWORK。"""
    conn = APIConnectionError(message="conn", request=SimpleNamespace())
    with pytest.raises(AppError) as caught:
        ai_service.chat_completion([], api_key=_PLAIN, client=_mock_client(conn))
    assert caught.value.code == AI_NETWORK
    timeout = APITimeoutError(request=SimpleNamespace())
    with pytest.raises(AppError) as caught:
        ai_service.chat_completion([], api_key=_PLAIN, client=_mock_client(timeout))
    assert caught.value.code == AI_NETWORK


def test_chat_completion_unparseable() -> None:
    """响应结构缺失 → AI_NETWORK。"""
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(choices=[])
    with pytest.raises(AppError) as caught:
        ai_service.chat_completion([], api_key=_PLAIN, client=client)
    assert caught.value.code == AI_NETWORK


def test_chat_completion_empty_content() -> None:
    """空内容 → AI_NETWORK。"""
    with pytest.raises(AppError) as caught:
        ai_service.chat_completion([], api_key=_PLAIN, client=_mock_client(""))
    assert caught.value.code == AI_NETWORK


def test_append_disclaimer() -> None:
    """免责声明追加：中/英文案正确且不重复。"""
    zh = ai_service.append_disclaimer("分析", "zh")
    assert zh.endswith("AI 分析由大模型生成，仅供参考，不构成专业建议。")
    assert ai_service.append_disclaimer(zh, "zh") == zh  # 去重
    en = ai_service.append_disclaimer("analysis", "en")
    assert "for reference only" in en
    assert ai_service.append_disclaimer(en, "en") == en

