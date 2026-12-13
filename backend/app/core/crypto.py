"""API Key 的对称加密工具。

数据库只保存 Fernet 密文，调用模型前才解密。Fernet 自带完整性校验，
适合当前项目对第三方 API Key 的加密需求。
"""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _get_fernet() -> Fernet:
    """从环境变量读取并构造 Fernet 实例。"""
    key = settings.llm_api_key_encryption_key.get_secret_value()
    if not key:
        raise RuntimeError("未配置 LLM_API_KEY_ENCRYPTION_KEY")

    return Fernet(key.encode("utf-8"))


def encrypt_api_key(api_key: str) -> str:
    """加密 API Key，返回可保存到数据库的密文字符串。"""
    normalized = api_key.strip()
    if not normalized:
        raise ValueError("API Key 不能为空")

    return _get_fernet().encrypt(normalized.encode("utf-8")).decode("utf-8")


def decrypt_api_key(ciphertext: str) -> str:
    """解密 API Key，仅供测试连接和模型调用使用。"""
    try:
        plaintext = _get_fernet().decrypt(ciphertext.encode("utf-8"))
    except InvalidToken as exc:
        raise ValueError("API Key 解密失败，可能是加密密钥已变更") from exc

    return plaintext.decode("utf-8")


def get_api_key_last4(api_key: str) -> str | None:
    """提取展示用最后四位；过短的 Key 不保存尾号。"""
    normalized = api_key.strip()
    if len(normalized) < 8:
        return None

    return normalized[-4:]
