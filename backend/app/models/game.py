"""小游戏相关模型：题库、游戏局、游戏轮次。"""

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import UTCDateTime


class GameType(str, Enum):
    """第一版支持的五种小游戏。"""

    riddle = "riddle"
    idiom = "idiom"
    poem_next = "poemNext"
    poem_chain = "poemChain"
    brain = "brain"


class GameSessionStatus(str, Enum):
    active = "active"
    completed = "completed"
    abandoned = "abandoned"


class GameRoundStatus(str, Enum):
    asking = "asking"
    answered = "answered"
    skipped = "skipped"


def _enum_values(enum_type: type[Enum]) -> list[str]:
    return [item.value for item in enum_type]


def _game_type_enum() -> SAEnum:
    """复用同一个游戏类型枚举定义，避免三张表的枚举配置不一致。"""
    return SAEnum(
        GameType,
        native_enum=False,
        length=30,
        name="ck_game_type",
        values_callable=_enum_values,
    )


class GamePrompt(Base):
    """全局游戏题库。

    第一版题库由 seed 脚本写入，页面不提供题库 CRUD。
    GameRound 会保存题目/答案/提示快照，之后修改题库不影响历史游戏。
    """

    __tablename__ = "game_prompts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    key: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        comment="稳定的种子数据 key，例如 riddle_001",
    )
    game_type: Mapped[str] = mapped_column(
        _game_type_enum(),
        nullable=False,
        comment="riddle/idiom/poemNext/poemChain/brain",
    )
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    # JSON 数组：同一道题可接受的其他答案写法。
    answer_aliases: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    hint_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        Index("ix_game_prompts_type_active_sort", "game_type", "is_active", "sort_order"),
    )


class GameSession(Base):
    """一个会话中的一局游戏。"""

    __tablename__ = "game_sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    game_type: Mapped[str] = mapped_column(
        _game_type_enum(),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        SAEnum(
            GameSessionStatus,
            native_enum=False,
            length=20,
            name="ck_game_sessions_status",
            values_callable=_enum_values,
        ),
        nullable=False,
        default=GameSessionStatus.active.value,
        comment="active/completed/abandoned",
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_rounds: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_round_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (
        Index("ix_game_sessions_conversation_status", "conversation_id", "status"),
        # 同一会话最多一个 active 游戏，和 GenerationRun 的处理方式一致。
        Index(
            "uq_game_sessions_one_active_per_conversation",
            "conversation_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )


class GameRound(Base):
    """一局游戏中的一道题。

    题目、答案和提示都保存快照，避免之后修改题库影响历史轮次。
    """

    __tablename__ = "game_rounds"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    game_session_id: Mapped[UUID] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    # 冗余会话归属，方便按会话查询游戏消息，也便于做越权校验。
    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    round_no: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("game_prompts.id", ondelete="SET NULL"),
        nullable=True,
    )

    # 题目/答案/提示快照。
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    answer_aliases: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    hint_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    user_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    client_message_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="一次答题提交的幂等 ID",
    )
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    status: Mapped[str] = mapped_column(
        SAEnum(
            GameRoundStatus,
            native_enum=False,
            length=20,
            name="ck_game_rounds_status",
            values_callable=_enum_values,
        ),
        nullable=False,
        default=GameRoundStatus.asking.value,
        comment="asking/answered/skipped",
    )
    hint_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    answered_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "game_session_id",
            "round_no",
            name="uq_game_rounds_session_round_no",
        ),
        UniqueConstraint(
            "game_session_id",
            "client_message_id",
            name="uq_game_rounds_session_client_message_id",
        ),
        Index("ix_game_rounds_session_status", "game_session_id", "status"),
    )
