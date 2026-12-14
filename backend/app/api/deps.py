from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.assistant_service import AssistantService
from app.services.conversation_service import ConversationService
from app.services.llm_profiles_service import LLMProfilesService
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
