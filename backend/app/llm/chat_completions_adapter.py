"""OpenAI Chat Completions 协议适配器。

负责：
- POST/chat/completions 的请求结构；
- choices[0].message.content 的文本提取；
- prompt_tokens / completion_tokens 的 usage 转换。

不负责消息落库、事务、重试或标题更新。
"""

import logging
from collections.abc import AsyncIterator
from typing import Any

from app.core.exceptions import AppError
from app.llm.common import (
    close_client,
    create_openai_client,
    extract_text,
    map_provider_error,
    read_field,
)
from app.llm.contracts import (
    ClientFactory,
    LLMAdapter,
    LLMCompleted,
    LLMMessage,
    LLMResult,
    LLMStreamEvent,
    LLMTextDelta,
    LLMUsage,
)
from app.models.llm_profiles import LLMProfile

logger = logging.getLogger("app.llm.chat_completions")


def extract_chat_completion_result(response: Any) -> LLMResult:
    """把原始 Chat Completions 响应转换为统一的 LLMResult。"""
    choices = read_field(response, "choices", []) or []
    if not choices:
        return LLMResult(content="")

    choice = choices[0]
    message = read_field(choice, "message")
    content = extract_text(read_field(message, "content", "")).strip()
    usage = read_field(response, "usage")

    return LLMResult(
        content=content,
        input_tokens=int(read_field(usage, "prompt_tokens", 0) or 0),
        output_tokens=int(read_field(usage, "completion_tokens", 0) or 0),
        finish_reason=read_field(choice, "finish_reason"),
    )


class ChatCompletionsAdapter(LLMAdapter):
    """Chat Completions 协议实现。"""

    def __init__(self, client_factory: ClientFactory | None = None) -> None:
        self.client_factory = client_factory

    async def complete(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> LLMResult:
        client = create_openai_client(profile, api_key, self.client_factory)

        try:
            # Chat Completions 把 system/user/assistant 统一放在 messages 数组。
            request: dict[str, Any] = {
                "model": profile.model_name,
                "messages": [
                    {"role": message.role, "content": message.content}
                    for message in messages
                ],
                "max_tokens": profile.max_output_tokens,
            }

            # 不是所有模型都支持 temperature。
            # 例如阿里百炼的 kimi-k3 系列会返回 400：
            # Parameter 'temperature'=0.7 is not supported for kimi-k3 model.
            # 因此配置为空时完全不发送该字段，使用模型自身默认值。
            if profile.temperature is not None:
                request["temperature"] = profile.temperature

            response = await client.chat.completions.create(**request)
            return extract_chat_completion_result(response)
        except AppError:
            raise
        except Exception as exc:
            # 记录 provider/model/异常类型即可，禁止打印 API Key 和完整请求内容。
            logger.warning(
                "Chat Completions call failed provider=%s model=%s error_type=%s",
                profile.provider,
                profile.model_name,
                type(exc).__name__,
            )
            raise map_provider_error(exc) from exc
        finally:
            await close_client(client)


    async def stream(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> AsyncIterator[LLMStreamEvent]:
        """以 SSE 方式消费 /chat/completions 流，并转换成统一事件。"""
        client = create_openai_client(profile, api_key, self.client_factory)
        finish_reason: str | None = None

        try:
            request: dict[str, Any] = {
                "model": profile.model_name,
                "messages": [
                    {"role": message.role, "content": message.content}
                    for message in messages
                ],
                "max_tokens": profile.max_output_tokens,
                "stream": True,
            }
            # 不主动传 stream_options.include_usage：
            # 它是 OpenAI 的扩展字段，部分 OpenAI-compatible 供应商会直接返回 400。
            # 如果供应商自己在流末尾返回 usage，下面仍然会转换成 LLMUsage。
            if profile.temperature is not None:
                request["temperature"] = profile.temperature

            stream = await client.chat.completions.create(**request)
            async for chunk in stream:
                choices = read_field(chunk, "choices", []) or []
                if choices:
                    choice = choices[0]
                    delta = read_field(choice, "delta")
                    text = extract_text(read_field(delta, "content", ""))
                    if text:
                        yield LLMTextDelta(text)
                    finish_reason = read_field(choice, "finish_reason") or finish_reason

                chunk_usage = read_field(chunk, "usage")
                if chunk_usage is not None:
                    yield LLMUsage(
                        input_tokens=int(read_field(chunk_usage, "prompt_tokens", 0) or 0),
                        output_tokens=int(
                            read_field(chunk_usage, "completion_tokens", 0) or 0
                        ),
                    )

            yield LLMCompleted(finish_reason=finish_reason)
        except AppError:
            raise
        except Exception as exc:
            logger.warning(
                "Chat Completions stream failed provider=%s model=%s error_type=%s",
                profile.provider,
                profile.model_name,
                type(exc).__name__,
            )
            raise map_provider_error(exc) from exc
        finally:
            await close_client(client)
