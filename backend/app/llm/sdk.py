"""模型 SDK 的公共基础设施。

这里只放与具体协议无关的底层工具：
- 创建/关闭 AsyncOpenAI 客户端；
- 读取普通对象或 dict 字段；
- 兼容文本片段格式；
- 规范化 Base URL；
- 把 OpenAI SDK 异常转换成统一业务异常。

这里不放 Chat Completions 或 Responses 的请求结构，也不放业务事务。
"""

from collections.abc import Callable
from typing import Any

import openai
from openai import AsyncOpenAI

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError
from app.models.llm_profiles import LLMProfile

# 仅供单元测试注入假 SDK 客户端，不是业务扩展点。
SDKClientFactory = Callable[[LLMProfile, str | None], Any]


def read_field(value: Any, key: str, default: Any = None) -> Any:
    """同时兼容 Pydantic 对象和普通 dict。"""
    if isinstance(value, dict):
        return value.get(key, default)
    return getattr(value, key, default)


def extract_text(value: Any) -> str:
    """兼容字符串和列表形式的多段文本内容。"""
    if isinstance(value, str):
        return value
    if not isinstance(value, list):
        return ""

    parts: list[str] = []
    for item in value:
        if isinstance(item, str):
            parts.append(item)
            continue
        text = read_field(item, "text") or read_field(item, "content")
        if isinstance(text, str):
            parts.append(text)
    return "".join(parts)


def normalize_base_url(base_url: str) -> str:
    """把用户填写的 Base URL 统一成 SDK 需要的根路径。

    有些供应商会直接复制完整的 /chat/completions 或 /responses 地址，
    这里去掉协议后缀，SDK 自己再拼接对应路径，避免出现重复后缀。
    """
    normalized = base_url.strip().rstrip("/")
    for suffix in ("/chat/completions", "/responses"):
        if normalized.endswith(suffix):
            normalized = normalized[: -len(suffix)].rstrip("/")
    return normalized


def create_openai_client(
    profile: LLMProfile,
    api_key: str | None,
    client_factory: SDKClientFactory | None = None,
) -> Any:
    """创建当前请求使用的 AsyncOpenAI 客户端。

    本地 Ollama 等无 Key 服务使用 not-needed 占位，避免 SDK 初始化失败。
    """
    if client_factory is not None:
        return client_factory(profile, api_key)

    return AsyncOpenAI(
        api_key=api_key or "not-needed",
        base_url=normalize_base_url(profile.base_url),
        timeout=profile.timeout_seconds,
        max_retries=1,
    )


async def close_client(client: Any) -> None:
    """关闭 SDK 客户端，释放底层连接。"""
    close = getattr(client, "close", None)
    if close is not None:
        await close()


def _extract_provider_message(exc: Exception) -> str | None:
    """提取供应商 4xx/5xx 响应中的安全错误说明，供开发环境定位参数问题。"""
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error", body)
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str) and message.strip():
                return message.strip()[:500]

    response = getattr(exc, "response", None)
    if response is not None:
        text_value = getattr(response, "text", "") or ""
        if isinstance(text_value, str) and text_value.strip():
            return text_value.strip()[:500]
    return None


def map_provider_error(exc: Exception) -> AppError:
    """把 SDK 异常转换成统一的 50201 业务错误。"""
    if isinstance(exc, openai.APITimeoutError):
        message = "模型服务响应超时，请稍后重试"
    elif isinstance(exc, openai.AuthenticationError):
        message = "模型服务鉴权失败，请检查 API Key"
    elif isinstance(exc, openai.RateLimitError):
        message = "模型服务请求过于频繁，请稍后重试"
    elif isinstance(exc, openai.APIConnectionError):
        message = "无法连接模型服务，请检查 Base URL 和网络"
    elif isinstance(exc, openai.APIStatusError):
        message = f"模型服务调用失败（HTTP {exc.status_code}）"
    else:
        message = "模型服务暂时不可用，请稍后重试"

    data = None
    if isinstance(exc, openai.APIStatusError):
        provider_message = _extract_provider_message(exc)
        data = {
            "providerStatus": exc.status_code,
            "providerMessage": provider_message or "供应商未返回详细说明",
        }

    return AppError(
        code=ErrorCode.EXTERNAL_SERVICE_ERROR,
        message=message,
        status_code=502,
        data=data,
    )
