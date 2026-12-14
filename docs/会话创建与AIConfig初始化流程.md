# 会话创建与 AIConfig 初始化流程

本文定义创建会话时 AIConfig 的来源、默认值解析、事务顺序，以及会话尚未获得 ID 时如何创建关联配置。

---

# 1. 核心结论

创建会话时：

```text
用户只选择助手
```

不选择 AIConfig。

AIConfig 由后端自动创建：

```text
AssistantPreset 默认值
        +
ToneTemplate 默认语气
        ↓
Conversation 创建时自动生成一份 AIConfig
```

一个会话创建成功后必须同时存在：

```text
Conversation
AIConfig
greeting Message
```

这三条记录应在同一个事务中写入。

---

# 2. AIConfig 不是预先存在的配置

当前版本没有“全局 AIConfig 模板”，也没有“创建会话前先选择 AIConfig”。

数据关系：

```text
Conversation 1:1 AIConfig
```

没有 Conversation 时，AIConfig 没有归属，因此不能先选择一条 AIConfig 再创建会话。

正确顺序：

```text
创建 Conversation
  -> 得到 conversation.id
  -> 创建 AIConfig(conversation_id=conversation.id)
```

---

# 3. AIConfig 默认值来源

创建会话时选择：

```json
{
  "assistantKey": "listen",
  "title": null
}
```

后端读取 `AssistantPreset`：

```json
{
  "id": "preset-uuid",
  "key": "listen",
  "version": 1,
  "name": "树洞",
  "greeting": "在呢。想说啥就说，我不急着给你出主意。",
  "systemPrompt": "你是一个耐心、温和的倾听者……",
  "defaultAiName": "小记",
  "defaultUserName": "你",
  "defaultToneKey": "gentle",
  "defaultToneText": "像朋友一样，有耐心，说话简短，不急着给建议。",
  "defaultMaxReplyLen": 80
}
```

然后根据 `defaultToneKey` 查询 `ToneTemplate`：

```json
{
  "id": "tone-uuid",
  "key": "gentle",
  "name": "温和",
  "description": "像朋友一样，有耐心，说话简短，不急着给建议。"
}
```

最终生成 AIConfig：

```json
{
  "conversationId": "conversation-uuid",
  "assistantPresetId": "preset-uuid",
  "assistantPresetVersion": 1,
  "assistantSystemPrompt": "你是一个耐心、温和的倾听者……",
  "aiName": "小记",
  "userName": "你",
  "toneTemplateId": "tone-uuid",
  "toneKey": "gentle",
  "toneText": "像朋友一样，有耐心，说话简短，不急着给建议。",
  "maxReplyLen": 80,
  "version": 1
}
```

---

# 4. 默认字段映射

| AIConfig 字段 | 默认来源 |
|---|---|
| `assistant_preset_id` | `AssistantPreset.id` |
| `assistant_preset_version` | `AssistantPreset.version` |
| `assistant_system_prompt` | `AssistantPreset.system_prompt` |
| `ai_name` | `AssistantPreset.default_ai_name` |
| `user_name` | `AssistantPreset.default_user_name` |
| `tone_template_id` | 根据 `default_tone_key` 查到的 `ToneTemplate.id` |
| `tone_key` | `AssistantPreset.default_tone_key` |
| `tone_text` | `ToneTemplate.description` |
| `max_reply_len` | `AssistantPreset.default_max_reply_len` |
| `version` | 固定为 `1` |

---

# 5. 默认语气解析顺序

推荐使用以下顺序：

```text
1. 使用 assistant_preset.default_tone_key 查询启用的 ToneTemplate
2. 如果找不到，使用 assistant_preset.default_tone_text
3. 如果仍为空，使用通用兜底文案
4. toneTemplateId 和 toneKey 可以为空
```

示例：

```python
tone = await self.tone_service.get_active_tone_by_key(
    preset.default_tone_key,
    user_id,
)

tone_text = (
    tone.description
    if tone is not None
    else preset.default_tone_text or "自然、简洁、不过度说教"
)
```

建议不要因为默认语气模板不存在而阻止会话创建。

---

# 6. 默认 LLM Profile 不参与 AIConfig

创建会话时不需要：

- 模型 URL；
- 模型名称；
- API Key；
- temperature；
- max output tokens。

这些属于 LLM Profile。

生成消息时才读取：

```text
当前 AIConfig
  +
当前默认 LLM Profile
```

如果还没有默认 LLM Profile：

- 会话仍可创建；
- greeting 仍可展示；
- 用户发送消息时返回明确错误。

推荐错误：

```json
{
  "code": 40903,
  "data": null,
  "message": "尚未配置默认模型，请先前往设置页配置"
}
```

---

# 7. 为什么此时会话还没有 ID

SQLAlchemy 使用 `uuid4` 默认值时，常见情况是：

```python
conversation = Conversation(...)
print(conversation.id)
```

此时 `conversation.id` 可能是 `None`。

原因是 Python 默认值或数据库默认值通常会在执行 INSERT 时生成。

没有执行 INSERT 前，AIConfig 无法安全获得：

```text
conversation_id
```

---

# 8. 使用 flush 获取会话 ID

`flush()` 会执行 SQL INSERT，但不会提交事务。

```python
self.db.add(conversation)
await self.db.flush()
```

执行后：

```python
conversation.id  # UUID
```

但此时数据尚未 commit：

```text
其他数据库连接看不到这条记录
当前事务可以继续使用 conversation.id
异常时仍然可以 rollback
```

这是创建关联数据最适合的时机。

---

# 9. 推荐事务顺序

```text
BEGIN
  查询 AssistantPreset
  查询 ToneTemplate
  INSERT Conversation
  FLUSH -> 获得 conversation.id
  INSERT AIConfig(conversation_id)
  INSERT greeting Message(conversation_id)
  更新 conversation.last_message_at
COMMIT
```

---

# 10. Service 完整写法

```python
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_config import AIConfig
from app.models.conversation import Conversation
from app.models.message import Message
from app.schemas.conversation import ConversationCreate
from app.services.assistant_service import AssistantService
from app.services.tone_service import ToneService


class ConversationService:
    def __init__(
        self,
        db: AsyncSession,
        assistant_service: AssistantService,
        tone_service: ToneService,
    ):
        self.db = db
        self.assistant_service = assistant_service
        self.tone_service = tone_service

    async def create_conversation(
        self,
        payload: ConversationCreate,
        user_id: UUID,
    ) -> Conversation:
        # 1. 读取助手预设
        preset = await self.assistant_service.get_assistant_by_key(
            payload.assistant_key
        )

        # 2. 读取默认语气
        tone = await self.tone_service.get_active_tone_by_key(
            preset.default_tone_key,
            user_id,
        )

        tone_text = (
            tone.description
            if tone is not None
            else preset.default_tone_text or "自然、简洁、不过度说教"
        )

        try:
            # 3. 创建会话
            conversation = Conversation(
                user_id=user_id,
                assistant_preset_id=preset.id,
                title=payload.title or preset.name,
                status="active",
            )
            self.db.add(conversation)

            # 4. 执行 INSERT，但暂不 commit
            await self.db.flush()

            # 此时 conversation.id 已经有值
            conversation_id = conversation.id

            # 5. 创建会话级 AIConfig
            ai_config = AIConfig(
                conversation_id=conversation_id,
                assistant_preset_id=preset.id,
                assistant_preset_version=preset.version,
                assistant_system_prompt=preset.system_prompt,
                ai_name=preset.default_ai_name,
                user_name=preset.default_user_name,
                tone_template_id=tone.id if tone is not None else None,
                tone_key=preset.default_tone_key,
                tone_text=tone_text,
                max_reply_len=preset.default_max_reply_len,
                version=1,
            )
            self.db.add(ai_config)

            # 6. 创建 greeting 消息
            greeting = Message(
                conversation_id=conversation_id,
                role="assistant",
                kind="greeting",
                content=preset.greeting,
                status="completed",
                created_at=datetime.now(UTC),
            )
            self.db.add(greeting)

            conversation.last_message_at = greeting.created_at

            # 7. 统一提交
            await self.db.commit()
            await self.db.refresh(conversation)

            return conversation

        except Exception:
            await self.db.rollback()
            raise
```

---

# 11. 为什么不是先 commit Conversation

不要这样做：

```python
self.db.add(conversation)
await self.db.commit()
```

然后再创建 AIConfig。

问题：

- 会话可能创建成功，但 AIConfig 创建失败；
- 数据库会留下不完整会话；
- 用户看到没有配置的会话；
- 后续生成消息无法确定人格；
- 补偿删除逻辑复杂。

正确方式：

```text
Conversation + AIConfig + greeting
必须在同一个事务中成功或失败
```

---

# 12. flush 和 commit 的区别

| 操作 | 执行 INSERT | 生成 ID | 其他事务可见 | 可以回滚 |
|---|---:|---:|---:|---:|
| `flush()` | 是 | 是 | 否 | 是 |
| `commit()` | 是 | 是 | 是 | 否 |

因此：

```text
flush 用于拿到关联 ID
commit 用于最终提交整个业务事务
```

---

# 13. 另一种方式：应用层提前生成 UUID

也可以手动生成：

```python
from uuid import uuid4

conversation_id = uuid4()

conversation = Conversation(
    id=conversation_id,
    ...
)

ai_config = AIConfig(
    conversation_id=conversation_id,
    ...
)
```

这样不依赖 flush 获取 ID。

但仍然建议在创建关联数据后统一 commit。

当前项目已使用 SQLAlchemy `default=uuid4`，因此推荐使用 `flush()`，让 ORM 统一生成 ID。

---

# 14. 当前 get_db 的提交行为

当前 `get_db` 在依赖结束时也会执行：

```python
await session.commit()
```

所以如果 Service 内部也 commit，请求结束时会发生第二次 commit。

第二次 commit 通常是空操作，不会造成错误，但项目长期应统一事务边界。

推荐目标：

```text
写业务 Service 明确控制 commit / rollback
get_db 只负责 Session 生命周期和兜底回滚
```

在调整 `get_db` 前，可以暂时沿用当前项目既有写法：Service 内显式 commit，并在异常时 rollback。

---

# 15. 不要直接使用 `async with db.begin()` 的原因

如果之前已经执行过查询：

```python
preset = await self.assistant_service.get_assistant_by_key(...)
```

当前 Session 通常已经自动开启事务。

此时再写：

```python
async with self.db.begin():
    ...
```

可能报：

```text
A transaction is already begun on this Session
```

因此当前项目中使用：

```python
try:
    ...
    await self.db.flush()
    ...
    await self.db.commit()
except Exception:
    await self.db.rollback()
    raise
```

更直接，也更适合现有 Session 配置。

---

# 16. 返回给前端的会话详情

创建成功后建议返回：

```json
{
  "id": "conversation-uuid",
  "title": "树洞",
  "assistantKey": "listen",
  "status": "active",
  "aiConfig": {
    "conversationId": "conversation-uuid",
    "aiName": "小记",
    "userName": "你",
    "toneKey": "gentle",
    "toneText": "像朋友一样，有耐心，说话简短，不急着给建议。",
    "maxReplyLen": 80,
    "version": 1
  },
  "messages": [
    {
      "role": "assistant",
      "kind": "greeting",
      "content": "在呢。想说啥就说，我不急着给你出主意。",
      "status": "completed"
    }
  ]
}
```

前端创建会话后可以直接进入聊天页，不需要再次请求创建 AIConfig。

---

# 17. 后续配置修改

创建时：

```text
AIConfig.version = 1
```

用户修改：

```text
PATCH /conversations/{conversationId}/ai-config
```

成功：

```text
AIConfig.version = 2
```

恢复助手默认：

```text
POST /conversations/{conversationId}/ai-config/reset
```

重新从 AssistantPreset 和 ToneTemplate 组合默认值，并将 `version` 加一。

---

# 18. 验收清单

```text
[ ] 创建会话只要求 assistantKey
[ ] title 可选，不传时使用助手名称
[ ] 后端通过 assistantKey 查询启用中的助手
[ ] Conversation.assistant_preset_id 使用 AssistantPreset.id
[ ] 根据 default_tone_key 查询默认语气
[ ] 语气缺失时有文本兜底
[ ] 先 INSERT Conversation 并 flush 获取 ID
[ ] AIConfig 与 Conversation 使用同一个事务
[ ] greeting Message 与 Conversation 使用同一个事务
[ ] AIConfig.version 初始为 1
[ ] AIConfig 保存 assistant prompt 和 toneText 快照
[ ] LLM Profile 不复制进 AIConfig
[ ] 任意一步失败时整体 rollback
[ ] 创建完成后返回 Conversation + AIConfig + greeting
```
