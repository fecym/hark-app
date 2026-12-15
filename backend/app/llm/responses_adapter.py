"""OpenAI Responses 协议适配器。

负责：
- /responses 的输入映射：system -> instructions，其余消息 -> input；
- response.output_text 或 output[].content[].text 的文本提取；
- input_tokens / output_tokens 的 usage 转换。

不负责消息落库、事务、重试或标题更新。
"""

import logging
from collections.abc import AsyncIterator
from typing import Any

from app.core.error_codes import ErrorCode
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

logger = logging.getLogger("app.llm.responses")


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
    finish_reason = read_field(incomplete, "reason") or read_field(response, "status")

    return LLMResult(
        content=content,
        input_tokens=int(read_field(usage, "input_tokens", 0) or 0),
        output_tokens=int(read_field(usage, "output_tokens", 0) or 0),
        finish_reason=finish_reason,
    )


class ResponsesAdapter(LLMAdapter):
    """Responses 协议实现。"""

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

        # Responses 不允许把 system 当作普通 input 消息放在最前面：
        # system prompt 放 instructions；user/assistant 对话放 input。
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
        # temperature 是可选参数；为空时不传，避免模型不支持该字段时返回 400。
        if profile.temperature is not None:
            kwargs["temperature"] = profile.temperature
        instructions = "\n\n".join(system_parts).strip()
        if instructions:
            kwargs["instructions"] = instructions

        try:
            response = await client.responses.create(**kwargs)
            return extract_responses_result(response)
        except AppError:
            raise
        except Exception as exc:
            logger.warning(
                "Responses call failed provider=%s model=%s error_type=%s",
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
        """以 SSE 方式消费 /responses 流，并转换成统一事件。"""
        client = create_openai_client(profile, api_key, self.client_factory)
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
            "stream": True,
        }
        if profile.temperature is not None:
            kwargs["temperature"] = profile.temperature
        instructions = "\n\n".join(system_parts).strip()
        if instructions:
            kwargs["instructions"] = instructions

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
                        input_tokens=int(read_field(usage, "input_tokens", 0) or 0),
                        output_tokens=int(read_field(usage, "output_tokens", 0) or 0),
                    )
                    # Responses 协议有明确的 completed/incomplete 结束事件。
                    # 不在这里“兜底伪造完成”，否则连接中途断开会被误判成正常结束；
                    # StreamMessageService 会检查是否收到 LLMCompleted 并返回流提前结束。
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
            logger.warning(
                "Responses stream failed provider=%s model=%s error_type=%s",
                profile.provider,
                profile.model_name,
                type(exc).__name__,
            )
            raise map_provider_error(exc) from exc
        finally:
            await close_client(client)
