# 后端 Service 分层与跨模块调用规范

本文记录当前项目关于以下问题的统一决策：

> 会话创建时 AIConfig 的默认值来源、flush 获取 ID 和事务写法，见：[会话创建与AIConfig初始化流程.md](./会话创建与AIConfig初始化流程.md)。

- 是否需要 Repository 层；
- Route 与 Service 的职责边界；
- Service 之间如何互相调用；
- 创建会话时助手预设和语气模板如何注入；
- ConversationService 是否需要注入 LLMProfilesService；
- Conversation 关联助手预设时使用 ID 还是 key；
- 多个 Service 如何共享数据库事务。

---

# 1. 核心结论

当前项目统一采用：

```text
Route -> Service -> SQLAlchemy AsyncSession -> Database
```

不强制采用：

```text
Route -> Service -> Repository -> Database
```

也不采用：

```text
Route -> 所有业务逻辑 + 所有 SQL + commit
```

推荐依赖方向：

```text
Route
  -> ConversationService
      ├─ AssistantService（只读）
      ├─ ToneService（只读）
      └─ 直接使用 AsyncSession 写入会话相关数据
```

发送消息和生成回复时：

```text
Route
  -> ChatService
      ├─ ConversationService
      ├─ LLMProfilesService
      ├─ MessageService
      └─ LLMClient
```

---

# 2. Route、Service、Repository 的职责

## 2.1 Route

Route 只负责 HTTP 相关逻辑：

- 接收请求；
- Pydantic 参数校验；
- 鉴权依赖；
- 获取当前用户；
- 调用 Service；
- 返回统一响应格式。

示例：

```python
@router.post("", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    service: ConversationServiceDep,
    current_user: CurrentUserDep,
):
    conversation = await service.create_conversation(
        payload,
        current_user.id,
    )
    return success_response(
        data=ConversationOut.model_validate(conversation),
        message="创建会话成功",
        status_code=status.HTTP_201_CREATED,
    )
```

Route 不应该负责：

- 查询助手预设；
- 查询语气模板；
- 组装 AIConfig；
- 创建 greeting Message；
- 控制事务；
- 拼装多个 Service 的业务步骤。

---

## 2.2 Service

Service 负责一个完整业务用例：

- 业务规则；
- 权限和归属校验；
- SQL 查询；
- 对象组装；
- 事务提交和回滚；
- 业务异常转换。

例如创建会话：

```text
校验 assistantKey
读取 AssistantPreset
读取默认 ToneTemplate
创建 Conversation
复制默认值创建 AIConfig
创建 greeting Message
更新 lastMessageAt
commit
```

这些步骤都属于 ConversationService。

---

## 2.3 Repository

Repository 是可选层，不是 FastAPI 或 SQLAlchemy 的强制要求。

适合使用 Repository 的情况：

- 同一个复杂查询被多个 Service 使用；
- 查询包含多表 JOIN、游标分页和复杂过滤；
- 需要支持多种数据源；
- 需要隔离 ORM 与领域模型；
- Service 已经过大，需要拆分数据访问逻辑；
- 团队协作中需要明确数据访问边界。

不需要 Repository 的情况：

- 单表简单 CRUD；
- `session.get(Model, id)`；
- 只有一条简单 `select()`；
- 为了“架构看起来完整”而机械创建 Repository。

错误示例：

```python
class UserRepository:
    async def get_by_id(self, user_id: UUID):
        return await self.db.get(User, user_id)
```

如果这个方法只被一个 Service 使用，且没有额外规则，通常没有必要单独包一层。

---

# 3. 当前项目的 Repository 决策

当前建议：

1. 不要求每张表都创建 Repository；
2. 简单查询直接写在 Service；
3. 复杂查询先写成 Service 私有方法；
4. 复杂查询被多个 Service 重复使用时，再提取 Repository；
5. 已有 Repository 可以继续使用，但不再作为所有新模块的强制规范。

目录可以从：

```text
app/
├─ api/
├─ models/
├─ repositories/
├─ schemas/
└─ services/
```

逐步简化为：

```text
app/
├─ api/
├─ models/
├─ schemas/
├─ services/
├─ db/
├─ core/
└─ utils/
```

`repositories/` 是否保留，取决于后续查询复杂度，而不是出于形式要求。

---

# 4. Service 之间如何调用

同一个后端进程内，Service 之间直接调用方法，不要通过 HTTP 调用自己的接口。

推荐：

```python
preset = await self.assistant_service.get_active_preset_by_key(
    payload.assistant_key
)
```

不推荐：

```python
httpx.get("http://localhost:8000/api/assistants/listen")
```

原因：

- 多一次网络请求；
- 需要处理内部认证；
- 事务无法自然共享；
- 错误链路更长；
- 部署地址和端口产生额外耦合；
- 测试更加复杂。

`GET /api/assistants` 只是给前端调用的 HTTP 入口，不是后端内部调用的唯一入口。

---

# 5. 创建会话时的依赖关系

## 5.1 推荐结构

```text
Route
  -> ConversationService
      ├─ AssistantService
      ├─ ToneService
      ├─ 写入 Conversation
      ├─ 写入 AIConfig
      └─ 写入 greeting Message
```

ConversationService 负责编排整个业务用例。

AssistantService 和 ToneService 只负责读取和校验各自的数据。

---

## 5.2 在 deps.py 中组装依赖

```python
def get_conversation_service(
    db: DbSession,
    assistant_service: AssistantServiceDep,
    tone_service: ToneServiceDep,
) -> ConversationService:
    return ConversationService(
        db=db,
        assistant_service=assistant_service,
        tone_service=tone_service,
    )


ConversationServiceDep = Annotated[
    ConversationService,
    Depends(get_conversation_service),
]
```

FastAPI 会完成以下解析：

```text
ConversationServiceDep
  -> get_conversation_service
      -> DbSession
          -> get_db
      -> AssistantServiceDep
          -> get_assistant_service
      -> ToneServiceDep
          -> get_tone_service
```

FastAPI 默认缓存同一次请求中的相同依赖，因此这些 Service 通常共享同一个 `AsyncSession`。

---

## 5.3 ConversationService 示例

```python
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
        # 1. 读取启用的助手预设
        preset = await self.assistant_service.get_active_preset_by_key(
            payload.assistant_key
        )

        # 2. 读取当前用户可使用的默认语气
        tone = await self.tone_service.get_active_tone_by_key(
            preset.default_tone_key,
            user_id,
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
            await self.db.flush()

            # 4. 创建会话级 AIConfig
            ai_config = AIConfig(
                conversation_id=conversation.id,
                assistant_preset_id=preset.id,
                assistant_preset_version=preset.version,
                assistant_system_prompt=preset.system_prompt,
                ai_name=preset.default_ai_name,
                user_name=preset.default_user_name,
                tone_template_id=tone.id if tone else None,
                tone_key=preset.default_tone_key,
                tone_text=tone.description if tone else preset.default_tone_text,
                max_reply_len=preset.default_max_reply_len,
                version=1,
            )
            self.db.add(ai_config)

            # 5. 创建 greeting Message
            greeting = Message(
                conversation_id=conversation.id,
                role="assistant",
                kind="greeting",
                content=preset.greeting,
                status="completed",
            )
            self.db.add(greeting)
            conversation.last_message_at = greeting.created_at

            await self.db.commit()
            await self.db.refresh(conversation)
            return conversation

        except Exception:
            await self.db.rollback()
            raise
```

---

# 6. 为什么不在 Route 中编排助手和语气

以下写法不推荐：

```python
@router.post("")
async def create_conversation(
    payload: ConversationCreate,
    assistant_service: AssistantServiceDep,
    tone_service: ToneServiceDep,
    conversation_service: ConversationServiceDep,
    current_user: CurrentUserDep,
):
    preset = await assistant_service.get_active_preset_by_key(
        payload.assistant_key
    )
    tone = await tone_service.get_active_tone_by_key(
        preset.default_tone_key,
        current_user.id,
    )
    return await conversation_service.create(preset, tone, current_user.id)
```

问题：

1. Route 变成了业务编排器；
2. 其他内部调用方无法复用创建流程；
3. 测试必须同时构造多个 Service；
4. 事务边界分散；
5. Route 需要知道助手和语气的查询顺序；
6. 以后创建流程增加消息、配置、日志时会继续膨胀。

正确方式是：

```text
Route 只依赖 ConversationService
ConversationService 内部依赖 AssistantService 和 ToneService
```

---

# 7. AssistantService 和 ToneService 应提供只读内部方法

## 7.1 AssistantService

```python
class AssistantService:
    async def get_active_preset_by_key(
        self,
        assistant_key: str,
    ) -> AssistantPreset:
        result = await self.db.execute(
            select(AssistantPreset).where(
                AssistantPreset.key == assistant_key,
                AssistantPreset.is_active.is_(True),
            )
        )
        preset = result.scalar_one_or_none()
        if preset is None:
            raise AssistantNotFoundError(assistant_key)
        return preset
```

HTTP 路由也调用同一个方法：

```python
@router.get("/{assistant_key}")
async def get_assistant(
    assistant_key: str,
    service: AssistantServiceDep,
):
    preset = await service.get_active_preset_by_key(assistant_key)
    return success_response(
        data=AssistantOut.model_validate(preset),
        message="获取助手成功",
    )
```

这样助手启用规则和“助手不存在”异常只维护一处。

---

## 7.2 ToneService

```python
class ToneService:
    async def get_active_tone_by_key(
        self,
        tone_key: str,
        user_id: UUID,
    ) -> ToneTemplate | None:
        result = await self.db.execute(
            select(ToneTemplate).where(
                ToneTemplate.key == tone_key,
                ToneTemplate.is_active.is_(True),
                or_(
                    ToneTemplate.is_builtin.is_(True),
                    ToneTemplate.owner_user_id == user_id,
                ),
            )
        )
        return result.scalar_one_or_none()
```

语气模板存在两个规则：

- 内置语气所有用户可用；
- 自定义语气只允许所有者使用。

该规则属于 ToneService，不应由会话 Route 重复实现。

---

# 8. 是否存在循环依赖

允许：

```text
ConversationService -> AssistantService
ConversationService -> ToneService
```

避免：

```text
ConversationService -> AssistantService
AssistantService -> ConversationService
```

如果 AssistantService 以后需要统计会话使用量，可以：

- 查询 Conversation 表；
- 使用独立查询服务；
- 使用领域事件；
- 使用只读统计 Repository。

不要让 AssistantService 和 ConversationService 相互依赖。

---

# 9. ConversationService 是否注入 LLMProfilesService

结论：

> 不注入。

创建会话不需要调用大模型，也不需要模型 URL、模型名称或 API Key。

创建会话只创建：

- Conversation；
- AIConfig；
- greeting Message。

这些配置属于：

```text
assistant_preset + tone_template
```

LLM Profile 属于生成阶段：

```text
使用哪个模型服务
使用哪个模型
使用哪个 API Key
timeout / temperature / max output tokens
```

---

# 10. LLMProfilesService 应该注入到哪里

推荐注入 ChatService 或 GenerationService：

```text
Route
  -> ChatService
      ├─ ConversationService
      ├─ AIConfig 读取
      ├─ LLMProfilesService
      ├─ MessageService
      └─ LLMClient
```

示例：

```python
class ChatService:
    def __init__(
        self,
        db: AsyncSession,
        conversation_service: ConversationService,
        llm_profiles_service: LLMProfilesService,
        message_service: MessageService,
    ):
        self.db = db
        self.conversation_service = conversation_service
        self.llm_profiles_service = llm_profiles_service
        self.message_service = message_service

    async def send_message(
        self,
        conversation_id: UUID,
        payload: MessageCreate,
        user_id: UUID,
    ):
        conversation = await self.conversation_service.get_owned_conversation(
            conversation_id,
            user_id,
        )

        ai_config = await self.conversation_service.get_ai_config(
            conversation_id,
            user_id,
        )

        profile = await self.llm_profiles_service.get_default_profile(user_id)
        if profile is None:
            raise LLMProfileNotConfiguredError()

        api_key = await self.llm_profiles_service.get_decrypted_api_key(
            profile.id,
            user_id,
        )

        # 保存用户消息、调用模型、保存 AI 消息
        ...
```

---

# 11. 为什么 LLM Profile 不复制进 AIConfig

AIConfig 描述：

```text
这个会话怎么说话
```

LLM Profile 描述：

```text
通过哪个模型服务生成
```

生成时读取：

```text
AIConfig + 当前默认 LLM Profile
```

并写入 GenerationRun 快照：

```text
generation_run.ai_config_snapshot
generation_run.llm_profile_snapshot
```

如果创建会话时把 LLM Profile 复制进 AIConfig：

- 切换默认模型后旧会话不会使用新模型；
- 故障切换困难；
- 全局模型管理失去意义；
- 模型配置和人格配置耦合。

---

# 12. Conversation 关联助手预设：使用 ID 还是 key

统一决策：

```text
数据库关系：assistant_preset_id
API 字段：assistantKey
```

## 12.1 数据库使用 ID

```text
conversations.assistant_preset_id
    -> assistant_presets.id
```

原因：

- 外键约束；
- 数据一致性；
- key 修改不影响历史关系；
- 支持助手预设版本化；
- JOIN 和索引更规范；
- ID 永久不复用。

## 12.2 API 使用 key

```http
GET /api/assistants/listen
```

```json
{
  "assistantKey": "listen"
}
```

原因：

- 可读性好；
- 前端选择助手后直接传 key；
- 不需要前端关心数据库 UUID；
- 适合作为 API slug。

创建会话流程：

```text
POST /conversations { assistantKey: "listen" }
  -> 查询 AssistantPreset WHERE key = 'listen'
  -> conversations.assistant_preset_id = preset.id
  -> 从 preset 复制默认配置到 AIConfig
```

## 12.3 是否同时保存 key

默认不保存。

同时保存：

```text
assistant_preset_id
assistant_key
```

可能产生漂移：

```text
preset.id 对应 key = emotional_support
conversation.assistant_key 仍然是 listen
```

只有需要历史审计时才保存快照：

```text
assistant_preset_id
assistant_key_snapshot
assistant_name_snapshot
assistant_version_snapshot
```

主关系仍然使用 ID。

---

# 13. 所有 Service 必须共享同一个 AsyncSession

错误做法：

```python
class ConversationService:
    async def create(self):
        async with AsyncSessionLocal() as db:
            assistant_service = AssistantService(db)
            tone_service = ToneService(db)
```

问题：

- 绕过 FastAPI 请求级 Session 生命周期；
- 事务边界失控；
- 不同 Service 可能使用不同 Session；
- 测试替换困难。

正确做法：

```python
def get_conversation_service(
    db: DbSession,
    assistant_service: AssistantServiceDep,
    tone_service: ToneServiceDep,
) -> ConversationService:
    return ConversationService(
        db=db,
        assistant_service=assistant_service,
        tone_service=tone_service,
    )
```

AssistantService、ToneService 和 ConversationService 应共享由 `get_db` 创建的同一个 Session。

---

# 14. 事务边界

事务由执行完整业务用例的 Service 控制。

创建会话时：

```text
ConversationService
  BEGIN
    查询 AssistantPreset
    查询 ToneTemplate
    写入 Conversation
    写入 AIConfig
    写入 greeting Message
  COMMIT
```

AssistantService 和 ToneService 的只读方法不执行 commit。

如果任一步骤失败：

```text
ConversationService
  ROLLBACK
```

避免出现：

- 会话创建成功，但 AIConfig 没创建；
- AIConfig 创建成功，但 greeting 没创建；
- 消息创建成功，但 lastMessageAt 没更新。

---

# 15. 推荐模块结构

## 会话创建

```text
ConversationService
  -> AssistantService（只读）
  -> ToneService（只读）
  -> 直接写入 Conversation
  -> 直接写入 AIConfig
  -> 直接写入 greeting Message
```

## 消息生成

```text
ChatService
  -> ConversationService（会话和 AIConfig）
  -> LLMProfilesService（模型连接）
  -> MessageService（消息读写）
  -> LLMClient（模型调用）
```

## 游戏

```text
GameService
  -> ConversationService（校验会话归属）
  -> GamePromptService（题库）
  -> MessageService（游戏消息）
  -> AsyncSession（事务）
```

如果某个查询开始变复杂，再拆出：

```text
MessageRepository
GameRoundRepository
ConversationQueryRepository
```

---

# 16. 最终决策清单

```text
[ ] Route 不写业务编排和 SQL
[ ] Service 负责业务、SQL 和事务
[ ] 不为每张表强制创建 Repository
[ ] 复杂或重复查询再提取 Repository
[ ] Service 之间直接方法调用，不调用自己的 HTTP 接口
[ ] ConversationService 注入 AssistantService 和 ToneService
[ ] ConversationService 不注入 LLMProfilesService
[ ] LLMProfilesService 注入 ChatService / GenerationService
[ ] 同一个业务用例共享同一个 AsyncSession
[ ] 事务由完整业务用例的 Service 控制
[ ] Conversation 使用 assistant_preset_id 作为外键
[ ] API 使用 assistantKey 作为助手标识
[ ] LLM Profile 不复制进 AIConfig
[ ] 每次生成写入 AIConfig 和 LLM Profile 的快照
```
