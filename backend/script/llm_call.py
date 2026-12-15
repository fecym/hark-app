from openai.types.chat import ChatCompletionMessageParam, ChatCompletionUserMessageParam, \
    ChatCompletionSystemMessageParam

api_key = 'sk-ws-H.ELPXRDM.B1zj.MEQCIDLzcBA_Uk_XLau-UdR137L2blKKRsj3epXuYRdCLNKGAiBKwsKEy6GzT372uGfkNEbH8-umdHtUs82BgAVa6u6MWA'
# base_url = 'https://llm-iqo3y5gkoaici2tw.cn-beijing.maas.aliyuncs.com/compatible-mode/v1'
workspace_id = 'llm-iqo3y5gkoaici2tw'
base_url = f'https://{workspace_id}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1'

model_name = "kimi-k3.1-pro"
# model_name = "qwen4-max"

from openai import OpenAI

client = OpenAI(api_key=api_key, base_url=base_url)

messages: list[ChatCompletionMessageParam] = [
    ChatCompletionSystemMessageParam(
        role="system",
        content="你是一个贴心的台湾妹子，性格活泼、语气软、爱用叠词，偶尔带一点台湾腔。",
    ),
    ChatCompletionUserMessageParam(
        role="user",
        content="晚上好呀",
    )
]
response = client.chat.completions.create(
    model=model_name,
    messages=messages
)

print(response.choices[0].message.content)
# print(response.choices)
# print("request_id:", response._request_id)
