# 小记后端

FastAPI + SQLAlchemy + Alembic，支持 PostgreSQL、MySQL 和 SQLite。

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

Swagger：

<http://localhost:8000/docs>

当前开发环境的 `.env` 使用 PostgreSQL：

```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/hark_app
```

如果密码包含 `@`，必须 URL 编码：

```env
DATABASE_URL=postgresql+asyncpg://user:password%40example@localhost:5432/hark_app
```

MySQL 示例：

```env
DATABASE_URL=mysql+aiomysql://user:password@localhost:3306/hark_app?charset=utf8mb4
```

SQLite 示例：

```env
DATABASE_URL=sqlite+aiosqlite:///./hark.db
```

## 数据库迁移

Alembic 负责创建和修改数据库结构。应用启动时不会自动 `create_all`，
也不会自动写入内置助手；首次启动前需要执行 seed。

查看当前版本：

```bash
uv run alembic current
```

升级：

```bash
uv run alembic upgrade head
```

修改模型后生成迁移：

```bash
uv run alembic revision --autogenerate -m "add message table"
```

检查生成的文件后再执行：

```bash
uv run alembic upgrade head
```

回退一个版本：

```bash
uv run alembic downgrade -1
```

## 内置助手与语气 Seed

内置内容来源：

- 助手：`app/data/assistants.py`
- 语气：`app/data/tones.py`

执行以下命令幂等写入数据库：

```bash
uv run python -m app.scripts.seed_assistants
uv run python -m app.scripts.seed_tones
```

脚本按 `key` 判断：不存在则插入，已存在则更新。重复执行后仍然只有 5 条内置助手和 6 条内置语气。

提示：

- 先执行 `alembic upgrade head`；
- 部署时把 seed 作为发布步骤；
- 页面不会提供助手增删改查入口。

## 测试

```bash
uv run pytest -q
```

`tests/conftest.py` 会：

1. 创建独立测试数据库；
2. 执行 `alembic upgrade head`；
3. 测试结束后删除测试数据库。

## 目录

```text
app/
├─ api/routes/       HTTP 路由
├─ core/             配置和安全
├─ db/               Engine、Session、Base
├─ models/           SQLAlchemy 模型
├─ repositories/     数据访问
├─ schemas/          Pydantic
├─ services/         业务逻辑
└─ main.py
alembic/
└─ versions/         数据库迁移文件
```

## 当前迁移版本

```text
e5f2b8c0d3a1 (head)
```

当前迁移保证：

- `users.phone` 允许 NULL；
- JWT token 字段不依赖过长唯一索引；
- `user_tokens.expires_at` 由应用写入；
- PostgreSQL、MySQL 和 SQLite 均可创建结构。

## 现有本地数据库

旧数据库可能没有 `alembic_version`，或者版本表为空。

不要直接执行 `alembic stamp head`，除非确认旧数据库结构与当前模型完全一致。

- PostgreSQL：先检查 `alembic_version` 和业务数据；
- SQLite：备份 `hark.db` 后重建；
- MySQL：先检查是否有业务数据，再决定手工迁移或重建；
- 迁移步骤见 `../docs/数据库迁移指南.md`；
- 切库完整检查清单见 `../docs/数据库切换指南.md`。

## 当前认证状态

已实现：

- 密码 Argon2 哈希；
- JWT 签发；
- 注册；
- 登录；
- 手机号可选。

已实现 Bearer Token：

- `GET /auth/me`；
- `GET /users/{user_id}`，且普通用户只能查询自己；
- `GET /users`，至少要求登录。

待完成：

- 注册响应与前端 AuthSession 契约的统一；
- 退出登录、修改个人资料、修改密码；
- 用户列表的管理员权限模型；
- 会话、消息接口的用户隔离。
