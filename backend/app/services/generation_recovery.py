"""生成任务启动恢复。

当前应用使用单进程/单实例模型：如果服务在 T1 之后、T2 之前崩溃，
数据库中可能留下 status='running' 的 GenerationRun 和 pending 的 assistant
消息。下一次应用启动时统一把它们标记为 failed，避免会话永久被 40904 卡住。

注意：多实例部署时不能简单在每次启动时清理所有 running 任务，否则会误伤
其他实例正在执行的任务；多实例场景应增加 started_at 超时判断或分布式租约。
"""

import logging

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import ErrorCode
from app.models import GenerationRun, Message
from app.models.message import MessageStatus
from app.utils.time import utc_now, utc_now_naive

logger = logging.getLogger("app.chat.recovery")

INTERRUPTED_MESSAGE = "服务重启，生成任务已中断，请重新发送消息"


async def fail_stale_running_generations(db: AsyncSession) -> int:
    """把上次进程遗留的 running 任务及其 assistant 消息标记为 failed。

    返回被恢复的 GenerationRun 数量，方便启动日志记录。
    """
    finished_at = utc_now()              # generation_runs.finished_at 是 TIMESTAMPTZ
    updated_at_naive = utc_now_naive()   # messages.updated_at 是 TIMESTAMP WITHOUT TIME ZONE

    running_runs = list(
        (
            await db.execute(
                select(GenerationRun).where(
                    GenerationRun.status == "running",
                )
            )
        )
        .scalars()
        .all()
    )
    if not running_runs:
        return 0

    run_ids = [run.id for run in running_runs]
    assistant_message_ids = [run.assistant_message_id for run in running_runs]

    # 1. 生成任务改为 failed，并保存可排查的错误信息。
    await db.execute(
        update(GenerationRun)
        .where(
            GenerationRun.id.in_(run_ids),
            GenerationRun.status == "running",
        )
        .values(
            status="failed",
            error_code=int(ErrorCode.INTERNAL_ERROR),
            error_message=INTERRUPTED_MESSAGE,
            finished_at=finished_at,
            updated_at=updated_at_naive,
        )
    )

    # 2. 只处理仍为 pending/streaming 的 assistant 占位消息，避免覆盖已完成历史。
    await db.execute(
        update(Message)
        .where(
            Message.id.in_(assistant_message_ids),
            Message.status.in_(
                [MessageStatus.pending, MessageStatus.streaming]
            ),
        )
        .values(
            status=MessageStatus.failed,
            metadata_={
                "errorCode": int(ErrorCode.INTERNAL_ERROR),
                "message": INTERRUPTED_MESSAGE,
            },
            updated_at=updated_at_naive,
        )
    )

    await db.commit()
    logger.info(
        "recovered interrupted generation runs count=%s",
        len(running_runs),
    )
    return len(running_runs)
