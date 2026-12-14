# FastAPI 依赖注入与 Service 规范

本文记录项目中 Service 如何通过 FastAPI 依赖注入进入路由，以及 `Annotated`、`Depends` 和 Service 工厂函数之间的关系。

> 如果对 Python 原生注解、`Annotated` 和 FastAPI 自动注入的区别不熟悉，建议先阅读：[Python类型注解与FastAPI依赖注入.md](./Python类型注解与FastAPI依赖注入.md)。

> 关于 Route、Service、Repository 的取舍，以及 ConversationService 如何调用 AssistantService、ToneService 和 LLMProfilesService，见：[后端Service分层与跨模块调用规范.md](./后端Service分层与跨模块调用规范.md)。

---

## 1. 结论先行

使用 Service 时， **不强制要求额外写一个工厂函数**。

但是，当 Service 的构造函数需要数据库会话时：

```python
class LLMProfilesService:
    def __init__(self, db: AsyncSession):
        self.db = db
```

不能直接这样声明：

```python
LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(LLMProfilesService),
]
```

因为 FastAPI 检查 `LLMProfilesService.__init__` 时，会把 `db: AsyncSession` 当成普通请求参数解析。`AsyncSession`
不是有效的请求字段类型，通常会看到类似错误：

```text
FastAPIError: Invalid args for response field!
Hint: check that <class 'sqlalchemy.ext.asyncio.session.AsyncSession'>
is a valid Pydantic field type.
```

当前项目推荐增加一个工厂函数，明确告诉 FastAPI `db` 从哪里来：

```python
def get_llm_profiles_service(db: DbSession) -> LLMProfilesService:
    return LLMProfilesService(db)


LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(get_llm_profiles_service),
]
```

---

## 2. `Annotated`、`Depends` 和工厂函数分别做什么

### `Annotated`

`Annotated` 是 Python 的类型注解工具，用来给类型附加元数据。它本身不负责创建依赖。

例如：

```python
LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(get_llm_profiles_service),
]
```

这里表达的含义是：

```text
路由参数类型是 LLMProfilesService
创建方式是 Depends(get_llm_profiles_service)
```

### `Depends`

`Depends` 才是 FastAPI 的依赖注入标记。

```python
Depends(get_llm_profiles_service)
```

表示 FastAPI 在请求进入路由前调用 `get_llm_profiles_service`，再把返回值传给路由函数。

### 工厂函数

工厂函数负责把底层依赖组装成 Service：

```python
def get_llm_profiles_service(db: DbSession) -> LLMProfilesService:
    return LLMProfilesService(db)
```

它不承载业务逻辑，只负责对象组装。

---

## 3. 当前项目推荐写法

### 3.1 在 `app/api/deps.py` 定义依赖

```python
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.llm_profiles_service import LLMProfilesService

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_llm_profiles_service(db: DbSession) -> LLMProfilesService:
    return LLMProfilesService(db)


LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(get_llm_profiles_service),
]
```

完整依赖链：

```text
Route
  -> LLMProfilesServiceDep
  -> get_llm_profiles_service(db)
  -> DbSession
  -> Depends(get_db)
  -> AsyncSession
```

### 3.2 在路由中使用

```python
from app.api.deps import LLMProfilesServiceDep


@router.get("")
async def list_llm_profiles(service: LLMProfilesServiceDep):
    profiles = await service.list_llm_profiles()
    return success_response(
        data=profiles,
        message="获取 llm 配置列表成功",
    )
```

路由不需要自己实例化：

```python
# 不需要
service = LLMProfilesService(db)
```

### 3.3 需要当前登录用户时

Router 级别鉴权：

```python
router = APIRouter(dependencies=[Depends(get_current_user)])
```

只表示该 Router 下所有接口必须登录， **不会自动把当前用户对象传给路由函数**。

如果创建 LLM Profile 时需要记录 `created_by_id`，还需要声明：

```python
from app.utils.auth import CurrentUserDep


@router.post("")
async def create_llm_profile(
        payload: LLMProfileCreate,
        service: LLMProfilesServiceDep,
        current_user: CurrentUserDep,
):
    return await service.create_llm_profile(
        payload=payload,
        created_by_id=current_user.id,
    )
```

---

## 4. 可以直接使用 `Depends(Class)` 的情况

`Depends(Class)` 本身是 FastAPI 支持的，但 Class 的构造函数参数必须能被 FastAPI 解析。

以下情况可以直接使用：

```python
class SimpleService:
    def say_hello(self) -> str:
        return "hello"


SimpleServiceDep = Annotated[SimpleService, Depends(SimpleService)]
```

因为 `SimpleService` 没有需要注入的构造参数。

也可以让构造函数参数本身带依赖标记：

```python
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db


class LLMProfilesService:
    def __init__(
            self,
            db: Annotated[AsyncSession, Depends(get_db)],
    ):
        self.db = db


LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(LLMProfilesService),
]
```

这种写法能够运行，但不推荐作为项目默认方案，因为 Service 层会直接依赖 FastAPI 的 `Depends` 和 `get_db`，导致业务层与 Web
框架耦合。

---

## 5. 不建议的写法

### 5.1 每个路由手动创建 Service

```python
async def list_llm_profiles(db: DbSession):
    service = LLMProfilesService(db)
    return await service.list_llm_profiles()
```

问题：

- 每个路由重复组装 Service；
- Service 构造方式变化时需要改多处；
- 测试时不容易统一替换 Service；
- 路由开始承担对象组装职责。

### 5.2 在 Service 构造函数中直接创建数据库会话

```python
class LLMProfilesService:
    def __init__(self):
        self.db = AsyncSessionLocal()
```

问题：

- 绕过了 FastAPI 的数据库会话生命周期；
- 请求结束后可能无法正确关闭连接；
- 测试难以替换数据库；
- 事务边界不清晰。

数据库会话应由 `get_db` 创建，由 Service 接收。

---

## 6. 各层职责

| 层         | 职责                                            |
|------------|-------------------------------------------------|
| Router     | HTTP 参数、鉴权声明、调用 Service、返回统一响应 |
| Deps       | 依赖组装，例如 DB Session 和 Service 实例       |
| Service    | 业务规则、事务边界、异常转换                    |
| Repository | SQL 查询和数据持久化                            |

例如 LLM Profile：

```text
Router
  校验请求参数
  获取 LLMProfilesService
  ↓
Service
  校验默认配置规则
  加密 API Key
  提交事务
  ↓
Repository
  执行 SELECT / INSERT / UPDATE / DELETE
```

---

## 7. 判断是否需要工厂函数的规则

| Service 构造函数                                | 推荐写法                              |
|-------------------------------------------------|---------------------------------------|
| 没有构造参数                                    | 可以用 `Depends(Service)`             |
| `db: AsyncSession`，未加依赖标记                | 使用工厂函数                          |
| 有多个普通依赖                                  | 使用工厂函数                          |
| 构造函数自己使用 `Annotated[..., Depends(...)]` | 可以直接 `Depends(Service)`，但不推荐 |
| 只需要在一个路由临时使用                        | 仍建议先定义依赖别名，保持统一        |

---

## 8. 本次 LLM Profiles 的开发顺序

新增 LLM Profiles 时，按以下依赖顺序开发：

```text
1. models/llm_profile.py
2. models/__init__.py 导入 LLMProfile
3. Alembic migration
4. schemas/llm_profile.py
5. repository
6. service
7. deps.py 依赖
8. routes
```

顺序不能随意调换，原因如下：

1. 先定义 Model，确定数据库字段和 ORM 类型；
2. 在 `models/__init__.py` 导入 `LLMProfile`，Alembic 才能通过 `Base.metadata` 发现新表；
3. 生成并检查 migration，确保表、索引和约束真正写入数据库；
4. Schema 负责请求参数校验和 camelCase 响应字段；
5. Repository 只实现数据库查询；
6. Service 负责业务规则、事务和异常转换；
7. `deps.py` 将 DB Session 组装成 `LLMProfilesService`；
8. Routes 最后接入 HTTP 路径、鉴权、Service 调用和统一响应。

对应的推荐文件职责：

```text
Model:      app/models/llm_profile.py
Schema:     app/schemas/llm_profile.py
Repository: app/repositories/llm_profile_repository.py
Service:    app/services/llm_profile_service.py
Deps:       app/api/deps.py
Router:     app/api/routes/llm_profiles.py
```

完成以上 8 步后，再补充：

```text
9. 需要当前用户时额外声明 CurrentUserDep
10. 验证路由路径、权限、统一响应和异常格式
```

---

## 9. 常见报错

### `Invalid args for response field ... AsyncSession`

原因：

```python
Depends(LLMProfilesService)
```

FastAPI 无法解析构造函数中的：

```python
db: AsyncSession
```

解决：

- 增加 Service 工厂函数；或
- 给构造函数参数增加 `Depends(get_db)`。

### Router 已加鉴权，但拿不到当前用户

原因：

```python
router = APIRouter(dependencies=[Depends(get_current_user)])
```

只完成鉴权，不注入用户参数。

解决：

```python
async def route(current_user: CurrentUserDep):
    ...
```

### `Depends(Class)` 与 `Depends(factory)` 怎么选

- 推荐：`Depends(factory)`，让 Service 保持纯 Python 类；
- 条件允许：`Depends(Class)`，仅适用于构造函数无需额外解析的情况；
- 不推荐：在路由中手动创建 Service。

---

## 10. 最终建议

当前项目统一采用：

```python
def get_xxx_service(db: DbSession) -> XxxService:
    return XxxService(db)


XxxServiceDep = Annotated[
    XxxService,
    Depends(get_xxx_service),
]
```

路由中：

```python
async def route(service: XxxServiceDep):
    ...
```

这不是 FastAPI 的硬性语法要求，而是当前项目为了保持依赖清晰、分层稳定和方便测试所采用的统一规范。
