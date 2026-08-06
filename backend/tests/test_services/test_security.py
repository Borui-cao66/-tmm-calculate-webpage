"""密钥脱敏与 Fernet 加解密测试。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app import security
from app.security import decrypt_secret, encrypt_secret, mask_secret

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_mask_empty() -> None:
    assert mask_secret("") == ""


def test_mask_short_secret() -> None:
    assert mask_secret("abcdef") == "******"


def test_mask_normal_secret() -> None:
    masked = mask_secret("sk-abcdefghijklmnop")
    assert masked == "sk-" + "***" + "mnop"
    assert len(masked) == 10


def test_mask_does_not_leak_middle() -> None:
    masked = mask_secret("sk-1234567890")
    assert "1234567" not in masked


def test_encrypt_decrypt_roundtrip(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """加密-解密往返一致，密文不泄露明文。"""
    monkeypatch.setattr(security, "KEY_FILE_PATH", tmp_path / ".secret.key")
    token = encrypt_secret("sk-abcdef123456")
    assert token != "sk-abcdef123456"
    assert decrypt_secret(token) == "sk-abcdef123456"


def test_key_file_created_and_reused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """密钥文件首次生成后复用，不反复改写。"""
    key_path = tmp_path / ".secret.key"
    monkeypatch.setattr(security, "KEY_FILE_PATH", key_path)
    first = security.load_or_create_key()
    assert key_path.exists()
    second = security.load_or_create_key()
    assert first == second
    assert key_path.read_bytes().strip() == first
