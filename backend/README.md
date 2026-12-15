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
a9d4e2c7b1f3 (head)
```

旧数据库处理、切库步骤、方言差异和排错见 [数据库迁移与切换指南.md](../docs/数据库迁移与切换指南.md)。

## 内置助手与语气 Seed

- 助手数据：`app/data/assistants.py`
- 语气数据：`app/data/tones.py`

```bash
uv run python -m app.scripts.seed_assistants
uv run python -m app.scripts.seed_tones
```

脚本按 `key` 幂等写入：当前固定为 5 个内置助手和 6 个内置语气，页面不提供增删改查入口。

## 测试

```bash
uv run pytest -q
```

`tests/conftest.py` 会创建独立测试库、执行 Alembic 迁移、写入种子数据，并在测试结束后清理。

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
