"""LLM 协议测试共用的假 SDK 对象。"""

from types import SimpleNamespace


class FakeAsyncStream:
    """模拟 OpenAI SDK 返回的异步流。"""

    def __init__(self, items):
        self._iterator = iter(items)

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self._iterator)
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class FakeChatCompletions:
    def __init__(self, content: str = "听起来有点累。"):
        self.calls = []
        self.content = content

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("stream"):
            return FakeAsyncStream(
                [
                    SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content="你好"),
                                finish_reason=None,
                            )
                        ],
                        usage=None,
                    ),
                    SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content="！"),
                                finish_reason=None,
                            )
                        ],
                        usage=None,
                    ),
                    SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content=None),
                                finish_reason="stop",
                            )
                        ],
                        usage=SimpleNamespace(
                            prompt_tokens=4,
                            completion_tokens=2,
                        ),
                    ),
                ]
            )
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=self.content),
                    finish_reason="stop",
                )
            ],
            usage=SimpleNamespace(prompt_tokens=12, completion_tokens=6),
        )


class FakeResponses:
    def __init__(self, output_text: str = "我也觉得这件事挺累人的。", stream_events=None):
        self.calls = []
        self.output_text = output_text
        self.stream_events = stream_events

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("stream"):
            events = self.stream_events or [
                SimpleNamespace(type="response.output_text.delta", delta="你好"),
                SimpleNamespace(type="response.output_text.delta", delta="！"),
                SimpleNamespace(
                    type="response.completed",
                    response=SimpleNamespace(
                        usage=SimpleNamespace(input_tokens=5, output_tokens=3),
                        status="completed",
                    ),
                ),
            ]
            return FakeAsyncStream(events)
        return SimpleNamespace(
            output_text=self.output_text,
            usage=SimpleNamespace(input_tokens=15, output_tokens=8),
            status="completed",
        )


class FakeOpenAIClient:
    def __init__(
        self,
        protocol: str,
        *,
        chat_content: str = "听起来有点累。",
        responses_output_text: str = "我也觉得这件事挺累人的。",
        responses_stream_events=None,
    ):
        self.chat = SimpleNamespace(completions=FakeChatCompletions(chat_content))
        self.responses = (
            FakeResponses(responses_output_text, responses_stream_events)
            if protocol == "responses"
            else None
        )
        self.closed = False

    async def close(self):
        self.closed = True


def make_profile(protocol: str, **overrides):
    profile = SimpleNamespace(
        provider="openai_compatible",
        api_protocol=protocol,
        base_url="https://provider.example/v1",
        model_name="test-model",
        timeout_seconds=60,
        temperature=0.7,
        max_output_tokens=512,
    )
    for key, value in overrides.items():
        setattr(profile, key, value)
    return profile
