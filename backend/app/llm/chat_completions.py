"""Chat Completions 协议实现。

只负责这一个协议：
- 请求结构：messages / max_tokens / temperature / stream；
- 同步响应：choices[0].message.content；
- 流式响应：choices[0].delta.content / usage / finish_reason。

同步和流式放在同一个文件，因为它们使用同一个请求结构和同一套协议语义；
如果以后新增协议，应新建另一个协议文件，而不是再拆 sync/stream 文件。
"""

from collections.abc import AsyncIterator
from typing import Any

from app.core.exceptions import AppError
from app.llm.sdk import (
    SDKClientFactory,
    close_client,
    create_openai_client,
    extract_text,
    map_provider_error,
    read_field,
)
from app.llm.types import (
    LLMCompleted,
    LLMMessage,
    LLMResult,
    LLMStreamEvent,
    LLMTextDelta,
    LLMUsage,
)
from app.models.llm_profiles import LLMProfile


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


class ChatCompletionsProtocol:
    """Chat Completions 协议的同步和流式调用。"""

    def __init__(self, client_factory: SDKClientFactory | None = None) -> None:
        self.client_factory = client_factory

    def _build_request(
        self,
        profile: LLMProfile,
        messages: list[LLMMessage],
        *,
        stream: bool,
    ) -> dict[str, Any]:
        """构造请求体。

        同步和流式只用 stream 字段区分，其他请求参数保持一致。
        """
        request: dict[str, Any] = {
            "model": profile.model_name,
            # Chat Completions 把 system/user/assistant 统一放在 messages 数组。
            "messages": [
                {"role": message.role, "content": message.content}
                for message in messages
            ],
            "max_tokens": profile.max_output_tokens,
        }
        if stream:
            request["stream"] = True

        # 不是所有模型都支持 temperature。
        # 例如阿里百炼的 kimi-k3 系列会返回 400：
        # Parameter 'temperature'=0.7 is not supported for kimi-k3 model.
        # 因此配置为空时完全不发送该字段，使用模型自身默认值。
        if profile.temperature is not None:
            request["temperature"] = profile.temperature

        return request

    async def complete(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> LLMResult:
        """同步调用：等待完整回复并返回统一结果。"""
        request = self._build_request(profile, messages, stream=False)
        client = create_openai_client(profile, api_key, self.client_factory)

        try:
            response = await client.chat.completions.create(**request)
            return extract_chat_completion_result(response)
        except AppError:
            raise
        except Exception as exc:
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
        """流式调用：把 Chat Completions chunk 转换为统一事件。"""
        request = self._build_request(profile, messages, stream=True)
        # 不主动传 stream_options.include_usage：
        # 它是 OpenAI 的扩展字段，部分 OpenAI-compatible 供应商会直接返回 400。
        # 如果供应商自己在流末尾返回 usage，下面仍然会转换成 LLMUsage。
        client = create_openai_client(profile, api_key, self.client_factory)
        finish_reason: str | None = None

        try:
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
                        input_tokens=int(
                            read_field(chunk_usage, "prompt_tokens", 0) or 0
                        ),
                        output_tokens=int(
                            read_field(chunk_usage, "completion_tokens", 0) or 0
                        ),
                    )

            yield LLMCompleted(finish_reason=finish_reason)
        except AppError:
            raise
        except Exception as exc:
            raise map_provider_error(exc) from exc
        finally:
            await close_client(client)
