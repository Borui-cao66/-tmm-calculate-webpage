"""安全工具：密钥脱敏；Fernet 对称加解密（AI API Key 加密落库）。"""

from __future__ import annotations

from cryptography.fernet import Fernet

from app.config import KEY_FILE_PATH


def mask_secret(secret: str) -> str:
    """脱敏：保留前 3 与后 4 位，中间替换为 ***。

    长度不足 8 时整体替换为 *。
    """
    if not secret:
        return ""
    if len(secret) <= 8:
        return "*" * len(secret)
    return secret[:3] + "***" + secret[-4:]


def load_or_create_key() -> bytes:
    """读取本地 Fernet 密钥；不存在则生成并持久化到 KEY_FILE_PATH。"""
    if KEY_FILE_PATH.exists():
        return KEY_FILE_PATH.read_bytes().strip()
    key = Fernet.generate_key()
    KEY_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    KEY_FILE_PATH.write_bytes(key)
    return key


def encrypt_secret(plaintext: str) -> str:
    """加密明文，返回可安全存储的 ASCII token。"""
    fernet = Fernet(load_or_create_key())
    return fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    """解密 token，返回原始明文。"""
    fernet = Fernet(load_or_create_key())
    return fernet.decrypt(token.encode("ascii")).decode("utf-8")
