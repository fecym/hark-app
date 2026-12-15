# Hark（hark-app）

AI 情绪陪伴聊天应用，前后端在同一个仓库中：

- 前端：Vue 3 + TypeScript + Vite + Vue Router + Pinia + Tailwind CSS
- 后端：Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic
- 数据库：PostgreSQL（测试/本地也支持 SQLite，代码保留 MySQL 兼容）
- 认证：JWT Bearer Token + `user_tokens` 服务端撤销
- 接口：统一响应 `{ code, data, message }`，字段 camelCase
- 模型：OpenAI-compatible SDK，支持 Chat Completions / Responses，同步 JSON 与 SSE 两种发送链路

## 当前范围

已实现：认证与用户、助手预设、内置/自定义语气、用户级 LLM Profile、会话与 1:1 AIConfig、消息同步/SSE、GenerationRun、自动标题，以及小游戏第一版（5 类固定题库、答题、提示、计分、退出和刷新恢复）。

尚未完成或待对齐：消息重试/重新生成、AIConfig reset 与 version 乐观锁校验，以及少量前后端契约差异。详见 [开发顺序与学习路线.md](./docs/开发顺序与学习路线.md)。

## 目录

```text
hark-app/
├─ frontend/
│  ├─ src/
│  │  ├─ api/            # 每个业务模块一个接口文件
│  │  ├─ components/     # 页面组件
│  │  ├─ composables/    # 页面级流程和功能域状态
│  │  ├─ services/       # HTTP、Token 等基础设施
│  │  ├─ stores/         # Pinia（只保留 authStore）
│  │  ├─ transports/     # 同步 JSON / SSE 消息传输
│  │  ├─ types/          # TypeScript 类型
│  │  └─ views/          # 登录、注册、聊天、个人中心、设置
│  ├─ .env.example
│  └─ package.json
├─ backend/
│  ├─ alembic/           # 数据库迁移
│  ├─ app/
│  │  ├─ api/routes/     # HTTP 路由
│  │  ├─ core/           # 配置、安全、异常、日志
│  │  ├─ db/             # Engine / Session / Base
│  │  ├─ llm/            # 类型、SDK、Chat Completions/Responses 协议和客户端
│  │  ├─ models/         # SQLAlchemy 模型
│  │  ├─ repositories/   # 可选数据访问层（用户/会话）
│  │  ├─ schemas/        # Pydantic
│  │  ├─ scripts/        # 种子脚本
│  │  ├─ services/       # 业务逻辑
│  │  └─ utils/          # 鉴权、响应、时间工具
│  ├─ tests/
│  └─ pyproject.toml
├─ docs/
├─ Makefile
└─ README.md
```

## 快速启动

### 1. 后端

```bash
cd backend
cp .env.example .env
uv sync

# 数据库结构由 Alembic 创建
uv run alembic upgrade head

# 写入内置助手、内置语气和小游戏题库
uv run python -m app.scripts.seed_assistants
uv run python -m app.scripts.seed_tones
uv run python -m app.scripts.seed_game_prompts

uv run uvicorn app.main:app --reload
```

- Swagger：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/api/health>

### 2. 前端

```bash
cd frontend
cp .env.example .env
pnpm install
pnpm dev
```

打开 <http://localhost:5173>。

前端 `.env` 中：

```env
VITE_API_BASE_URL=/api
VITE_CHAT_TRANSPORT=sse
```

把 `VITE_CHAT_TRANSPORT` 改为 `json` 即可切回同步消息备份链路。

## 常用命令

```bash
make install                       # 安装前后端依赖
make dev-api                       # 启动后端
make dev-web                       # 启动前端
make migrate                       # 升级数据库到 head
make migration name="add_xxx"      # 根据模型变化生成迁移
make test                          # 后端测试
make build                         # 前端类型检查 + 构建
```

## 文档

文档统一从 [docs/文档索引.md](./docs/文档索引.md) 进入：

- [产品需求与数据设计.md](./docs/产品需求与数据设计.md)
- [消息发送业务与开发设计.md](./docs/消息发送业务与开发设计.md)
- [后端架构与开发规范.md](./docs/后端架构与开发规范.md)
- [Python类型注解与FastAPI依赖注入.md](./docs/Python类型注解与FastAPI依赖注入.md)
- [异常处理与接口鉴权.md](./docs/异常处理与接口鉴权.md)
- [数据库迁移与切换指南.md](./docs/数据库迁移与切换指南.md)
- [前端架构与接口契约.md](./docs/前端架构与接口契约.md)
- [开发顺序与学习路线.md](./docs/开发顺序与学习路线.md)

`docs/原型.html` 是最初的交互原型，只作历史参考。

## 测试

```bash
cd backend
uv run pytest -q
```

测试会使用独立 SQLite 测试库，自动执行 Alembic 迁移、写入种子数据，并在结束时清理。
