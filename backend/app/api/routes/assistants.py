"""内置助手预设接口。"""

from fastapi import APIRouter

from app.api.deps import AssistantServiceDep
from app.models.assistant_presets import AssistantPreset
from app.schemas.assistant import AssistantOut
from app.utils.response import success_response

router = APIRouter()


def _assistant_out(assistant: AssistantPreset) -> AssistantOut:
    return AssistantOut.model_validate(assistant)


@router.get("")
async def list_assistants(service: AssistantServiceDep):
    """返回数据库中的启用助手，按 sort_order 排序。"""
    assistants = await service.list_assistants()
    return success_response(
        data=[_assistant_out(assistant) for assistant in assistants],
        message="获取助手列表成功",
    )


@router.get("/{assistant_key}")
async def get_assistant(assistant_key: str, service: AssistantServiceDep):
    """按 key 查询启用助手；没有数据时返回 code=0、data=null。"""
    assistant = await service.find_assistant_by_key(assistant_key)
    return success_response(
        data=_assistant_out(assistant) if assistant is not None else None,
        message="获取助手成功",
    )
