# Hark 后端

FastAPI + SQLAlchemy 2 + Alembic，当前开发数据库为 PostgreSQL，测试使用 SQLite。

## 启动

```bash
cd backend
cp .env.example .env
uv sync

uv run alembic upgrade head
uv run python -m app.scripts.seed_assistants
uv run python -m app.scripts.seed_tones
uv run python -m app.scripts.seed_game_prompts
uv run uvicorn app.main:app --reload
```

- Swagger：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/api/health>

数据库地址示例：

```env
# PostgreSQL
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/hark_app

# MySQL
DATABASE_URL=mysql+aiomysql://user:password@localhost:3306/hark_app?charset=utf8mb4

# SQLite
DATABASE_URL=sqlite+aiosqlite:///./hark.db
```

密码含特殊字符时必须 URL 编码，完整说明见 [数据库迁移与切换指南.md](../docs/数据库迁移与切换指南.md)。

## 数据库迁移

```bash
uv run alembic current
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "describe change"
uv run alembic check
```

应用启动不会执行 `create_all()`，所有结构变化必须通过 migration 提交。

当前迁移 head：

```text
5cb4cee60c9e (head)
```

旧数据库处理、切库步骤、方言差异和排错见 [数据库迁移与切换指南.md](../docs/数据库迁移与切换指南.md)。

## 内置数据 Seed

- 助手数据：`app/data/assistants.py`
- 语气数据：`app/data/tones.py`
- 小游戏题库：`app/data/game_prompts.py`

```bash
uv run python -m app.scripts.seed_assistants
uv run python -m app.scripts.seed_tones
uv run python -m app.scripts.seed_game_prompts
```

脚本都按 `key` 幂等写入：当前固定为 5 个内置助手、6 个内置语气和 30 道小游戏题目（5 类 × 6 题，每局随机抽 5 题且不重复）。页面不提供这些内置数据的增删改查入口。

## 小游戏第一版阅读顺序

```text
1. app/models/game.py          # 题库、游戏局、轮次三张表
2. app/schemas/game.py         # 开始/答题/提示/结束的请求响应模型
3. app/services/game_service.py # 状态机、判题、计分、幂等和事务
4. app/api/deps.py             # GameServiceDep 依赖组装
5. app/api/routes/games.py     # 两个前缀下的 5 个接口
6. tests/test_games.py         # 完整链路、越权、幂等和并发索引测试
```

核心规则：游戏状态以 `GameSession` / `GameRound` 为准，`messages` 只负责展示；游戏消息不会进入 LLM 上下文，游戏进行中普通聊天会被 `409 / 40903` 拦住。

## 测试

```bash
uv run pytest -q
```

`tests/conftest.py` 会创建独立测试库、执行 Alembic 迁移、写入助手/语气/小游戏题库种子数据，并在测试结束后清理。

## 目录

```text
app/
├─ api/routes/       HTTP 路由
├─ api/deps.py       依赖注入组装
├─ core/             配置、安全、错误码、异常、日志
├─ db/               Engine、Session、Base
├─ llm/              类型、SDK、Chat Completions/Responses 协议和客户端
├─ models/           SQLAlchemy 模型
├─ repositories/     可选数据访问层
├─ schemas/          Pydantic 请求/响应模型
├─ scripts/          种子脚本
├─ services/         业务逻辑
└─ utils/            鉴权、响应、时间工具
alembic/versions/    数据库迁移文件
tests/               pytest 测试
```

## 项目文档

- [产品需求与数据设计.md](../docs/产品需求与数据设计.md)
- [消息发送业务与开发设计.md](../docs/消息发送业务与开发设计.md)
- [后端架构与开发规范.md](../docs/后端架构与开发规范.md)
- [Python类型注解与FastAPI依赖注入.md](../docs/Python类型注解与FastAPI依赖注入.md)
- [异常处理与接口鉴权.md](../docs/异常处理与接口鉴权.md)
- [数据库迁移与切换指南.md](../docs/数据库迁移与切换指南.md)
- [前端架构与接口契约.md](../docs/前端架构与接口契约.md)
- [开发顺序与学习路线.md](../docs/开发顺序与学习路线.md)
