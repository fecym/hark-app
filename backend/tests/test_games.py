"""第一版小游戏接口测试。

覆盖：
- 题库 seed 幂等；
- 开始/恢复/提示/答题/结束完整流程；
- 计分、连对、最后一题结束和 summary 消息；
- 同一个 clientMessageId 的答题幂等；
- 越权访问、未登录访问；
- 游戏进行中禁止普通聊天；
- 同一会话只允许一个 active 游戏的数据库部分唯一索引。
"""

import asyncio
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.data.game_prompts import GAME_PROMPTS
from app.main import app
from app.models import GamePrompt, GameSession
from app.models.game import GameRound
from app.scripts.seed_game_prompts import seed_game_prompts
from app.utils.time import utc_now
from tests.conftest import TEST_DATABASE_URL


def register_and_login(client: TestClient) -> dict[str, str]:
    email = f"game-{uuid4()}@example.com"
    password = "password123"
    register = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "小游戏测试",
            "password": password,
        },
    )
    assert register.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


def create_conversation(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/api/conversations",
        headers=headers,
        json={"assistantKey": "listen"},
    )
    assert response.status_code == 200
    return response.json()["data"]["id"]


def start_game(
    client: TestClient,
    headers: dict[str, str],
    conversation_id: str,
    game_type: str = "riddle",
) -> dict:
    response = client.post(
        f"/api/conversations/{conversation_id}/games",
        headers=headers,
        json={"gameType": game_type},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    return body["data"]


def get_active_game(
    client: TestClient,
    headers: dict[str, str],
    conversation_id: str,
) -> dict | None:
    response = client.get(
        f"/api/conversations/{conversation_id}/active-game",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    return body["data"]


def fetch_round_answer(round_id: str) -> str:
    """测试里直接读题库答案，避免让测试依赖具体随机抽到哪道题。"""

    async def run() -> str:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as db:
                row = await db.execute(
                    select(GamePrompt.answer_text)
                    .join(GameRound, GameRound.prompt_id == GamePrompt.id)
                    .where(GameRound.id == UUID(round_id))
                )
                answer = row.scalar_one()
                return answer
        finally:
            await engine.dispose()

    return asyncio.run(run())


def submit_answer(
    client: TestClient,
    headers: dict[str, str],
    game_session_id: str,
    round_id: str,
    answer: str,
    client_message_id: str | None = None,
):
    return client.post(
        f"/api/game-sessions/{game_session_id}/answers",
        headers=headers,
        json={
            "clientMessageId": client_message_id or str(uuid4()),
            "answer": answer,
            "roundId": round_id,
        },
    )


def test_game_question_seed_is_idempotent() -> None:
    async def run() -> int:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as db:
                await seed_game_prompts(db)
                await seed_game_prompts(db)
                count = await db.scalar(select(func.count()).select_from(GamePrompt))
                return int(count or 0)
        finally:
            await engine.dispose()

    assert asyncio.run(run()) == len(GAME_PROMPTS)


def test_game_full_flow_scoring_hint_reload_and_finish() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)

        # 还没开始游戏时，是正常“可选查询为空”，不是 404。
        assert get_active_game(client, headers, conversation_id) is None

        # 非法游戏类型由 Pydantic 统一返回 422 / 42200。
        invalid_game = client.post(
            f"/api/conversations/{conversation_id}/games",
            headers=headers,
            json={"gameType": "does-not-exist"},
        )
        assert invalid_game.status_code == 422
        assert invalid_game.json()["code"] == 42200

        started = start_game(client, headers, conversation_id)
        game = started["gameSession"]
        round_1 = started["currentRound"]
        game_session_id = game["id"]

        assert game["status"] == "active"
        assert game["gameType"] == "riddle"
        assert game["totalRounds"] == 5
        assert game["currentRoundNo"] == 1
        assert game["score"] == 0
        assert round_1["roundNo"] == 1
        assert round_1["status"] == "asking"
        assert round_1["promptText"]
        assert len(started["messages"]) == 1
        question_message = started["messages"][0]
        assert question_message["kind"] == "gameQuestion"
        assert question_message["gameSessionId"] == game_session_id
        assert question_message["gameRoundId"] == round_1["id"]

        # 相同类型重复开始是幂等的，不会重复创建游戏局或题目消息。
        repeated_start = start_game(client, headers, conversation_id)
        assert repeated_start["gameSession"]["id"] == game_session_id
        assert repeated_start["messages"] == []

        # 已经有 active 游戏时，不能切换成另一类游戏。
        different_type = client.post(
            f"/api/conversations/{conversation_id}/games",
            headers=headers,
            json={"gameType": "idiom"},
        )
        assert different_type.status_code == 409
        assert different_type.json()["code"] == 40903

        restored = get_active_game(client, headers, conversation_id)
        assert restored is not None
        assert restored["gameSession"]["id"] == game_session_id
        assert restored["currentRound"]["id"] == round_1["id"]

        # 提示接口：第一次创建 gameHint，第二次返回同一条提示消息。
        hint_1 = client.post(
            f"/api/game-sessions/{game_session_id}/hint",
            headers=headers,
        )
        hint_2 = client.post(
            f"/api/game-sessions/{game_session_id}/hint",
            headers=headers,
        )
        assert hint_1.status_code == 200
        assert hint_2.status_code == 200
        hint_data_1 = hint_1.json()["data"]
        hint_data_2 = hint_2.json()["data"]
        assert hint_data_1["hintText"]
        assert hint_data_1["messages"][0]["kind"] == "gameHint"
        assert hint_data_1["messages"][0]["id"] == hint_data_2["messages"][0]["id"]

        # 第 1 题：答对。
        round_1_answer = fetch_round_answer(round_1["id"])
        first_client_id = str(uuid4())
        first_answer = submit_answer(
            client,
            headers,
            game_session_id,
            round_1["id"],
            round_1_answer,
            first_client_id,
        )
        assert first_answer.status_code == 200
        first_data = first_answer.json()["data"]
        assert first_data["isCorrect"] is True
        assert first_data["correctAnswer"] == round_1_answer
        assert first_data["gameSession"]["score"] == 10
        assert first_data["gameSession"]["correctCount"] == 1
        assert first_data["gameSession"]["streak"] == 1
        assert first_data["gameSession"]["maxStreak"] == 1
        assert first_data["gameSession"]["currentRoundNo"] == 2
        assert first_data["nextRound"]["roundNo"] == 2
        assert [item["kind"] for item in first_data["messages"]] == [
            "gameAnswer",
            "gameResult",
            "gameQuestion",
        ]
        assert all(item["gameSessionId"] == game_session_id for item in first_data["messages"])

        # 同一个 clientMessageId 重试，不重复判题、不重复加分。
        retry = submit_answer(
            client,
            headers,
            game_session_id,
            round_1["id"],
            round_1_answer,
            first_client_id,
        )
        assert retry.status_code == 200
        retry_data = retry.json()["data"]
        assert retry_data["isCorrect"] is True
        assert retry_data["gameSession"]["score"] == 10
        assert retry_data["gameSession"]["correctCount"] == 1

        # 用旧的 roundId 提交到已经推进的题目，应被 409 拦住。
        stale = submit_answer(
            client,
            headers,
            game_session_id,
            round_1["id"],
            round_1_answer,
        )
        assert stale.status_code == 409
        assert stale.json()["code"] == 40903

        # 第 2 题答对，第 3 题答错，第 4、5 题答对。
        # 预期最终：score=40, correctCount=4, streak=2, maxStreak=2。
        expected_results = {2: True, 3: False, 4: True, 5: True}
        final_data = None
        for round_no, should_be_correct in expected_results.items():
            active = get_active_game(client, headers, conversation_id)
            assert active is not None
            current_round = active["currentRound"]
            assert current_round["roundNo"] == round_no
            correct_answer = fetch_round_answer(current_round["id"])
            submitted_answer = correct_answer if should_be_correct else "__definitely_wrong__"
            response = submit_answer(
                client,
                headers,
                game_session_id,
                current_round["id"],
                submitted_answer,
            )
            assert response.status_code == 200
            final_data = response.json()["data"]
            assert final_data["isCorrect"] is should_be_correct
            if round_no < 5:
                assert final_data["gameSession"]["status"] == "active"
                assert final_data["nextRound"]["roundNo"] == round_no + 1
            else:
                assert final_data["nextRound"] is None

        assert final_data is not None
        final_session = final_data["gameSession"]
        assert final_session["status"] == "completed"
        assert final_session["score"] == 40
        assert final_session["correctCount"] == 4
        assert final_session["currentRoundNo"] == 5
        assert final_session["streak"] == 2
        assert final_session["maxStreak"] == 2
        assert final_data["messages"][-1]["kind"] == "gameSummary"
        assert "答对 4/5 题" in final_data["messages"][-1]["content"]

        # 游戏结束后 active-game 返回 null，并且可以再开一局新游戏。
        assert get_active_game(client, headers, conversation_id) is None
        next_game = start_game(client, headers, conversation_id, "idiom")
        assert next_game["gameSession"]["id"] != game_session_id
        assert next_game["gameSession"]["gameType"] == "idiom"

        # 历史消息中仍然保留本局战绩消息。
        history = client.get(
            f"/api/conversations/{conversation_id}/messages?limit=100",
            headers=headers,
        )
        assert history.status_code == 200
        kinds = [item["kind"] for item in history.json()["data"]["list"]]
        assert "gameSummary" in kinds


def test_exit_game_marks_abandoned_and_is_idempotent() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)
        started = start_game(client, headers, conversation_id)
        game_session_id = started["gameSession"]["id"]

        ended = client.post(
            f"/api/game-sessions/{game_session_id}/end",
            headers=headers,
        )
        assert ended.status_code == 200
        ended_data = ended.json()["data"]
        assert ended_data["gameSession"]["status"] == "abandoned"
        assert ended_data["messages"][0]["kind"] == "gameSummary"
        summary_id = ended_data["messages"][0]["id"]

        repeated = client.post(
            f"/api/game-sessions/{game_session_id}/end",
            headers=headers,
        )
        assert repeated.status_code == 200
        repeated_data = repeated.json()["data"]
        assert repeated_data["gameSession"]["status"] == "abandoned"
        assert repeated_data["messages"][0]["id"] == summary_id
        assert get_active_game(client, headers, conversation_id) is None


def test_game_rejects_cross_user_and_anonymous_access() -> None:
    with TestClient(app) as client:
        owner_headers = register_and_login(client)
        conversation_id = create_conversation(client, owner_headers)
        started = start_game(client, owner_headers, conversation_id)
        game_session_id = started["gameSession"]["id"]
        round_id = started["currentRound"]["id"]

        # 未登录：路由统一鉴权返回 401。
        anonymous = client.get(f"/api/conversations/{conversation_id}/active-game")
        assert anonymous.status_code == 401
        assert anonymous.json()["code"] == 40101

        other_headers = register_and_login(client)

        # 别人的会话按“资源不存在”处理，不泄露会话是否存在。
        other_active = client.get(
            f"/api/conversations/{conversation_id}/active-game",
            headers=other_headers,
        )
        assert other_active.status_code == 404
        assert other_active.json()["code"] == 40401

        other_start = client.post(
            f"/api/conversations/{conversation_id}/games",
            headers=other_headers,
            json={"gameType": "riddle"},
        )
        assert other_start.status_code == 404
        assert other_start.json()["code"] == 40401

        other_answer = submit_answer(
            client,
            other_headers,
            game_session_id,
            round_id,
            "随便回答",
        )
        assert other_answer.status_code == 404
        assert other_answer.json()["code"] == 40401

        other_hint = client.post(
            f"/api/game-sessions/{game_session_id}/hint",
            headers=other_headers,
        )
        assert other_hint.status_code == 404

        other_end = client.post(
            f"/api/game-sessions/{game_session_id}/end",
            headers=other_headers,
        )
        assert other_end.status_code == 404


def test_chat_is_blocked_while_game_is_active() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)
        start_game(client, headers, conversation_id)

        response = client.post(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": "游戏进行中不应该走普通聊天",
            },
        )
        assert response.status_code == 409
        assert response.json()["code"] == 40903
        assert response.json()["message"] == ("当前会话正在游戏中，请先结束游戏后再发送聊天消息")


def test_only_one_active_game_per_conversation_index() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)
        start_game(client, headers, conversation_id)

    async def insert_second_active_game() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as db:
                db.add(
                    GameSession(
                        conversation_id=UUID(conversation_id),
                        game_type="riddle",
                        status="active",
                        score=0,
                        correct_count=0,
                        total_rounds=5,
                        streak=0,
                        max_streak=0,
                        current_round_no=1,
                        started_at=utc_now(),
                    )
                )
                with pytest.raises(IntegrityError):
                    await db.commit()
                await db.rollback()
                # 确认原来的 active 游戏仍在。
                active_count = await db.scalar(
                    select(func.count())
                    .select_from(GameSession)
                    .where(
                        GameSession.conversation_id == UUID(conversation_id),
                        GameSession.status == "active",
                    )
                )
                assert active_count == 1
        finally:
            await engine.dispose()

    asyncio.run(insert_second_active_game())
