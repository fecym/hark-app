from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.llm import LLMClient
from app.services.assistant_service import AssistantService
from app.services.conversation_service import ConversationService
from app.services.game_service import GameService
from app.services.generation_lifecycle import GenerationLifecycle
from app.services.llm_profiles_service import LLMProfilesService
from app.services.send_message_service import SendMessageService
from app.services.stream_message_service import StreamMessageService
from app.services.tone_service import ToneService
from app.services.user_service import UserService

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_user_service(db: DbSession) -> UserService:
    return UserService(db)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


# 新增依赖需要这么做，不能直接用 Annotated[LLMProfilesService, Depends(LLMProfilesService)]
# 更准确地说，FastAPI 不是“执行 DbSession”，而是：
# 1. 看到参数是 db: DbSession；
# 2. 发现 DbSession 上挂着 Depends(get_db)；
# 3. 调用 get_db；
# 4. 从 get_db 拿到 AsyncSession；
# 5. 把 AsyncSession 传给 get_llm_profiles_service 的 db 参数。
# 直接执行会报错，因为缺少 db 参数，但是 fastapi 参与进来后就是自动执行的从而拿到 db 传递进去

# 可以这么理解：
# 函数定义时：
#     db 是空位
#
# FastAPI 解析依赖时：
#     FastAPI 用 get_db 的结果填上 db
#
# 函数真正执行时：
#     db 已经是 AsyncSession 实例
#
# 路由函数拿到时：
#     service 已经是 LLMProfilesService 实例
def get_llm_profiles_service(db: DbSession) -> LLMProfilesService:
    return LLMProfilesService(db)


LLMProfilesServiceDep = Annotated[LLMProfilesService, Depends(get_llm_profiles_service)]


# 助手预设
def get_assistant_service(db: DbSession) -> AssistantService:
    return AssistantService(db)


AssistantServiceDep = Annotated[
    AssistantService,
    Depends(get_assistant_service),
]


# 内置风格
def get_tone_service(db: DbSession) -> ToneService:
    return ToneService(db)


ToneServiceDep = Annotated[ToneService, Depends(get_tone_service)]


# 会话
def get_conversation_service(
        db: DbSession,
        assistant_service: AssistantServiceDep,
        tone_service: ToneServiceDep
) -> ConversationService:
    return ConversationService(db, assistant_service, tone_service)


ConversationServiceDep = Annotated[ConversationService, Depends(get_conversation_service)]


# 小游戏服务需要数据库会话和会话服务：
# - db 用来创建 GameSession/GameRound/Message 并管理事务；
# - conversation_service 用来校验会话是否属于当前用户。
# FastAPI 会先解析 Depends 中的 DbSession 和 ConversationServiceDep，
# 再把实例传进这个工厂函数，路由里只写 service: GameServiceDep 即可。
def get_game_service(
    db: DbSession,
    conversation_service: ConversationServiceDep,
) -> GameService:
    return GameService(db, conversation_service)


GameServiceDep = Annotated[GameService, Depends(get_game_service)]


def get_llm_client() -> LLMClient:
    return LLMClient()


LLMClientDep = Annotated[LLMClient, Depends(get_llm_client)]


def get_generation_lifecycle(
    db: DbSession,
    conversation_service: ConversationServiceDep,
    llm_profiles_service: LLMProfilesServiceDep,
) -> GenerationLifecycle:
    """创建同步/SSE 共享的业务生命周期。

    它只处理校验、幂等、T1/T2、上下文构建、标题和失败落库，不关心响应是 JSON 还是 SSE。
    两个发送服务复用同一套业务规则，避免以后修一个 bug 要改两份代码。
    """
    return GenerationLifecycle(
        db=db,
        conversation_service=conversation_service,
        llm_profiles_service=llm_profiles_service,
    )


GenerationLifecycleDep = Annotated[
    GenerationLifecycle,
    Depends(get_generation_lifecycle),
]


def get_send_message_service(
    lifecycle: GenerationLifecycleDep,
    llm_client: LLMClientDep,
) -> SendMessageService:
    """同步发送服务。

    LLMClient 同时实现 complete/stream，但 SendMessageService 的构造函数
    只接收 LLMCompleter，因此从类型上就看不到流式方法。
    """
    return SendMessageService(
        lifecycle=lifecycle,
        llm_completer=llm_client,
    )


SendMessageServiceDep = Annotated[
    SendMessageService,
    Depends(get_send_message_service),
]


def get_stream_message_service(
    lifecycle: GenerationLifecycleDep,
    llm_client: LLMClientDep,
) -> StreamMessageService:
    """SSE 发送服务。

    与同步服务相反，这里只把 LLMClient 当作 LLMStreamer 使用，
    不依赖 complete()，也不负责拼接 SSE 文本。
    """
    return StreamMessageService(
        lifecycle=lifecycle,
        llm_streamer=llm_client,
    )


StreamMessageServiceDep = Annotated[
    StreamMessageService,
    Depends(get_stream_message_service),
]
