"""使用 Fernet 加密和解密敏感记忆内容。"""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from .config import Settings, get_settings


class MemorySecretConfigurationError(RuntimeError):
    """表示敏感记忆加密密钥缺失或格式无效。"""


def get_memory_cipher(settings: Settings | None = None) -> Fernet:
    """根据环境变量创建 Fernet 实例，未配置时禁用敏感记忆功能。"""

    current_settings = settings or get_settings()
    if not current_settings.memory_secret_key:
        raise MemorySecretConfigurationError(
            "敏感记忆功能未启用：请配置 MEMORY_SECRET_KEY 后重启后端"
        )
    try:
        return Fernet(current_settings.memory_secret_key.encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise MemorySecretConfigurationError(
            "MEMORY_SECRET_KEY 格式无效，请使用 Fernet.generate_key() 生成密钥"
        ) from exc


def encrypt_secret(value: str, settings: Settings | None = None) -> str:
    """加密敏感明文并返回可存入数据库的字符串令牌。"""

    return get_memory_cipher(settings).encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: str, settings: Settings | None = None) -> str:
    """解密数据库中的敏感令牌，令牌无效时返回明确错误。"""

    try:
        return get_memory_cipher(settings).decrypt(value.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise MemorySecretConfigurationError(
            "敏感内容解密失败，请确认 MEMORY_SECRET_KEY 与入库时一致"
        ) from exc
