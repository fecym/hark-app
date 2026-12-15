"""Responses 协议实现。

只负责这一个协议：
- system prompt 放 instructions，其余消息放 input；
- 同步响应优先读取 output_text，必要时解析 output[].content[].text；
- 流式响应读取 output_text.delta / response.completed / response.incomplete。

同步和流式放在同一个文件，因为它们共享请求结构和协议语义。
"""

from collections.abc import AsyncIterator
from typing import Any

from app.core.error_codes import ErrorCode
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


def extract_responses_result(response: Any) -> LLMResult:
    """把原始 Responses 响应转换为统一的 LLMResult。"""
    content = extract_text(read_field(response, "output_text", "")).strip()

    if not content:
        # 原始 Responses 响应通常把文本放在 output[].content[].text。
        output_items = read_field(response, "output", []) or []
        parts: list[str] = []
        for item in output_items:
            contents = read_field(item, "content", []) or []
            for part in contents:
                if read_field(part, "type") in {"output_text", "text"}:
                    text = read_field(part, "text", "")
                    if isinstance(text, str):
                        parts.append(text)
        content = "".join(parts).strip()

    usage = read_field(response, "usage")
    incomplete = read_field(response, "incomplete_details")
    finish_reason = read_field(incomplete, "reason") or read_field(
        response,
        "status",
    )

    return LLMResult(
        content=content,
        input_tokens=int(read_field(usage, "input_tokens", 0) or 0),
        output_tokens=int(read_field(usage, "output_tokens", 0) or 0),
        finish_reason=finish_reason,
    )


class ResponsesProtocol:
    """Responses 协议的同步和流式调用。"""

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

        Responses 不允许把 system 当作普通 input 消息放在最前面：
        system prompt 放 instructions；user/assistant 对话放 input。
        """
        system_parts = [
            message.content for message in messages if message.role == "system"
        ]
        input_messages = [
            {"role": message.role, "content": message.content}
            for message in messages
            if message.role != "system"
        ]

        kwargs: dict[str, Any] = {
            "model": profile.model_name,
            "input": input_messages,
            "max_output_tokens": profile.max_output_tokens,
        }
        if stream:
            kwargs["stream"] = True
        if profile.temperature is not None:
            kwargs["temperature"] = profile.temperature
        instructions = "\n\n".join(system_parts).strip()
        if instructions:
            kwargs["instructions"] = instructions

        return kwargs

    async def complete(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> LLMResult:
        """同步调用：等待完整回复并返回统一结果。"""
        kwargs = self._build_request(profile, messages, stream=False)
        client = create_openai_client(profile, api_key, self.client_factory)

        try:
            response = await client.responses.create(**kwargs)
            return extract_responses_result(response)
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
        """流式调用：把 Responses event 转换为统一事件。"""
        kwargs = self._build_request(profile, messages, stream=True)
        client = create_openai_client(profile, api_key, self.client_factory)
        completed = False

        try:
            stream = await client.responses.create(**kwargs)
            async for event in stream:
                event_type = read_field(event, "type", "")
                if event_type == "response.output_text.delta":
                    text = read_field(event, "delta", "")
                    if isinstance(text, str) and text:
                        yield LLMTextDelta(text)
                elif event_type in {"response.completed", "response.incomplete"}:
                    response = read_field(event, "response", event)
                    usage = read_field(response, "usage")
                    yield LLMUsage(
                        input_tokens=int(
                            read_field(usage, "input_tokens", 0) or 0
                        ),
                        output_tokens=int(
                            read_field(usage, "output_tokens", 0) or 0
                        ),
                    )
                    # Responses 协议有明确的 completed/incomplete 结束事件。
                    # 不在这里“兜底伪造完成”，否则连接中途断开会被误判成正常结束。
                    yield LLMCompleted(
                        finish_reason=read_field(response, "status")
                        or event_type.removeprefix("response.")
                    )
                    completed = True
                elif event_type in {"error", "response.failed"}:
                    raise AppError(
                        code=ErrorCode.EXTERNAL_SERVICE_ERROR,
                        message="模型服务流式响应失败",
                        status_code=502,
                    )

            if not completed:
                raise AppError(
                    code=ErrorCode.EXTERNAL_SERVICE_ERROR,
                    message="模型流式响应提前结束",
                    status_code=502,
                )
        except AppError:
            raise
        except Exception as exc:
            raise map_provider_error(exc) from exc
        finally:
            await close_client(client)
