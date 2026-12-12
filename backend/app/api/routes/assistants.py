from fastapi import APIRouter

from app.data.assistants import ASSISTANTS
from app.schemas.assistant import AssistantOut

router = APIRouter()


@router.get("", response_model=list[AssistantOut])
async def list_assistants() -> list[AssistantOut]:
    """返回内置助手。

    这是在 Python 中练习“数据 -> Pydantic 模型 -> JSON”的最小例子。
    """
    return [AssistantOut(**assistant) for assistant in ASSISTANTS]
