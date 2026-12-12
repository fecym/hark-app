# 小记

AI 情绪陪伴聊天应用，前后端在同一个仓库：

- 前端：Vue 3 + TypeScript + Vite + Tailwind CSS + Pinia
- 后端：Python + FastAPI + Pydantic + SQLAlchemy + Alembic
- 认证：统一响应格式 + JWT Bearer Token（部分接口仍在完善）
- 数据库：PostgreSQL（也支持 SQLite / MySQL），结构由 Alembic 管理

## 目录

```text
hark-app/
├─ frontend/
│  ├─ src/components/        # 页面组件
│  ├─ src/views/             # 登录、注册、个人中心、聊天
│  ├─ src/services/          # 统一请求、Auth API、Token
│  ├─ src/stores/            # Pinia 状态
│  └─ src/router/            # 路由和登录守卫
├─ backend/
│  ├─ alembic/               # 数据库迁移
│  ├─ alembic.ini
│  ├─ app/
│  │  ├─ api/routes/         # HTTP 路由
│  │  ├─ core/               # 配置、安全
│  │  ├─ db/                 # Engine / Session / Base
│  │  ├─ models/             # SQLAlchemy 模型
│  │  ├─ repositories/       # 数据访问
│  │  ├─ schemas/            # Pydantic
│  │  ├─ services/           # 业务逻辑
│  │  └─ main.py
│  ├─ tests/
│  └─ pyproject.toml
├─ docs/
├─ Makefile
└─ README.md
```

## 前端启动

```bash
cd frontend
pnpm install
pnpm dev
```

打开 <http://localhost:5173>。

## 后端启动

```bash
cd backend
cp .env.example .env
uv sync

# 数据库结构由 Alembic 创建
uv run alembic upgrade head

uv run uvicorn app.main:app --reload
```

打开：

- Swagger：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/api/health>

应用启动时不再执行 `create_all`。

## 常用命令

```bash
make migrate                    # 升级到最新数据库结构
make migration name="add_message" # 根据模型变化生成迁移
make dev-api
make dev-web
make test
make build
make check
```

## Alembic 工作流

修改 `app/models/` 后：

```bash
cd backend
uv run alembic revision --autogenerate -m "describe your change"
```

生成迁移后必须打开文件检查：

- 新增/删除了哪些表；
- 字段类型是否正确；
- 是否有意外删除；
- 索引和外键是否完整；
- downgrade 是否可执行。

然后：

```bash
uv run alembic upgrade head
```

不要直接把 `--autogenerate` 生成的文件当成绝对正确。

详细说明：

[数据库迁移指南.md](/Users/fecym/Code/Project/hark-app/docs/数据库迁移指南.md)

切换数据库后的完整操作和检查清单：

[数据库切换指南.md](/Users/fecym/Code/Project/hark-app/docs/数据库切换指南.md)

## 当前认证状态

已实现：

- Argon2 密码哈希；
- 注册；
- 登录；
- JWT 签发；
- 手机号可选；
- 统一响应和全局异常处理。

待完成：

- 注册响应尚未返回 `accessToken`；
- 退出登录、修改个人资料和修改密码接口尚未完成；
- 用户列表尚未加入管理员权限模型；
- 普通用户只能查询自己的用户信息。

当前前端契约与规范：

- [前端认证接口契约.md](/Users/fecym/Code/Project/hark-app/docs/前端认证接口契约.md)
- [前端用户与语气接口契约.md](/Users/fecym/Code/Project/hark-app/docs/前端用户与语气接口契约.md)
- [前端状态与请求规范.md](/Users/fecym/Code/Project/hark-app/docs/前端状态与请求规范.md)

## 前端认证接口

前端统一处理：

```json
{
  "code": 0,
  "data": {},
  "message": "ok"
}
```

登录后自动携带：

```http
Authorization: Bearer <accessToken>
```

接口契约见上方“当前前端契约与规范”。

## 全局异常处理

HTTP、参数校验、数据完整性、SQLAlchemy 和未捕获异常统一返回：

```json
{"code": 500, "data": null, "message": "服务器内部错误"}
```

开发环境和生产环境展示不同内容：

[全局异常处理指南.md](/Users/fecym/Code/Project/hark-app/docs/全局异常处理指南.md)

鉴权和公开/受保护接口说明：

[接口鉴权指南.md](/Users/fecym/Code/Project/hark-app/docs/接口鉴权指南.md)

## 文档索引

项目文档总览：

[文档索引](/Users/fecym/Code/Project/hark-app/docs/文档索引.md)

当前核心设计文档：

[业务需求与接口设计.md](/Users/fecym/Code/Project/hark-app/docs/业务需求与接口设计.md)

[开发顺序与计划.md](/Users/fecym/Code/Project/hark-app/docs/开发顺序与计划.md)

## 测试

```bash
cd backend
uv run pytest -q
```

测试数据库会在测试开始时自动执行 Alembic 迁移，不会使用开发数据库。
