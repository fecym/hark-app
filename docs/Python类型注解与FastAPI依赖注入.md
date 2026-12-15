# Python 类型注解与 FastAPI 依赖注入

本文重点解释：

- 哪些能力来自 Python 原生语法；
- 哪些能力来自 FastAPI；
- 哪些只是当前项目自己的约定；
- `Annotated`、`Depends`、`DbSession`、`get_llm_profiles_service` 之间到底是什么关系；
- 为什么写了一个函数参数，FastAPI 就能把对象传进去；
- 为什么普通 Python 调用仍然必须手动传参。

相关文档：

- [后端架构与开发规范.md](./后端架构与开发规范.md)
- [异常处理与接口鉴权.md](./异常处理与接口鉴权.md)

---

# 1. 先给结论

可以把整套机制分成三层：

| 层级 | 代表内容 | 谁负责 |
|---|---|---|
| Python 原生 | `def`、参数、默认值、类型注解、`Annotated` | Python 语言 |
| FastAPI | `Depends`、依赖树、请求解析、自动注入 | FastAPI |
| 项目约定 | `DbSession`、`LLMProfilesServiceDep`、`deps.py`、Service/Repository 分层 | 当前项目 |

一句话概括：

> Python 只负责保存“这个参数需要什么”的说明；FastAPI 读取这些说明，并在请求到来时创建对象、填入参数。

Python 原生语法本身不会自动创建 Service，也不会自动打开数据库。

---

# 2. Python 原生部分

## 2.1 函数参数和类型注解

Python 原生函数：

```python
def greet(name: str) -> str:
    return f"hello {name}"
```

这里面：

```python
def
```

是 Python 原生语法，用来定义函数。

```python
name
```

是参数名。

```python
: str
```

是参数类型注解。

```python
-> str
```

是返回值类型注解。

但是 Python **不会强制检查**类型。

例如：

```python
print(greet(123))
```

仍然可以输出：

```text
hello 123
```

所以：

> Python 的类型注解主要用于提示、文档和框架读取，不是运行时强制验证。

---

## 2.2 不传参数仍然会报错

虽然类型注解不会强制检查，但普通函数参数仍然遵守 Python 的调用规则：

```python
def greet(name: str) -> str:
    return f"hello {name}"
```

这样调用：

```python
greet()
```

会报错：

```text
TypeError: greet() missing 1 required positional argument: 'name'
```

这说明：

> 类型注解不等于参数有默认值，也不等于框架会自动补参数。

只有在普通 Python 调用时手动传入参数：

```python
greet("Tom")
```

函数才能得到真正的值。

---

## 2.3 Python 原生默认值

Python 原生支持默认参数：

```python
def greet(name: str = "guest") -> str:
    return f"hello {name}"
```

此时可以这样调用：

```python
greet()
greet("Tom")
```

默认值是 Python 原生能力，和 FastAPI 无关。

下面的 `Depends(...)` 也是放在默认值的位置：

```python
async def route(
    service=Depends(get_llm_profiles_service),
):
    ...
```

但它本身不是 Python 自动注入。它只是把一个 FastAPI 的 `Depends` 对象放进默认值。

如果在 FastAPI 外面直接调用：

```python
route()
```

那么 `service` 得到的会是一个 `Depends` 对象，而不是 `LLMProfilesService`。

只有 FastAPI 看到这个默认值后，才会把它解释成依赖。

---

## 2.4 `Annotated` 是 Python 原生能力

`Annotated` 从 Python 3.9 开始进入标准库：

```python
from typing import Annotated
```

它允许给一个类型附加元数据：

```python
UserId = Annotated[int, "数据库用户ID"]
```

这里：

```python
int
```

是主类型。

```python
"数据库用户ID"
```

是附加元数据。

完整例子：

```python
from typing import Annotated

UserId = Annotated[int, "数据库用户ID"]


def load_user(user_id: UserId) -> None:
    print(user_id)
```

`UserId` 本质上仍然表示一种整数参数，只是额外携带了说明。

可以这样理解：

```text
UserId 的主类型 = int
UserId 的附加元数据 = ("数据库用户ID",)
```

`Annotated` 是 Python 原生语法，但 Python 不会因为附带了字符串就执行任何操作。

它只是把元数据保存在类型里。

---

## 2.5 `Annotated` 不会执行元数据

例如：

```python
from typing import Annotated, get_args

Value = Annotated[int, "hello"]
```

`"hello"` 只是元数据。

Python 不会：

- 输出 `"hello"`；
- 判断 `Value` 是否合法；
- 根据 `"hello"` 做任何事情；
- 自动创建 `int`。

它只是让其他工具以后可以读取这段信息。

FastAPI 正是其中一个会读取这些信息的工具。

---

## 2.6 `Annotated[AsyncSession, Depends(get_db)]` 中每部分的归属

```python
DbSession = Annotated[
    AsyncSession,
    Depends(get_db),
]
```

拆开看：

| 代码 | 归属 | 作用 |
|---|---|---|
| `Annotated` | Python 原生 | 给类型附加元数据 |
| `AsyncSession` | SQLAlchemy | 最终注入值的类型 |
| `Depends` | FastAPI | 告诉 FastAPI 如何获取依赖 |
| `get_db` | 当前项目 | 实际创建和关闭数据库会话的函数 |
| `DbSession` | 当前项目 | 项目定义的依赖类型别名 |

所以这行代码是：

```text
Python 原生能力
      +
FastAPI 依赖标记
      +
项目自己的数据库函数
```

组合起来的结果。

---

# 3. FastAPI 做了什么

## 3.1 `Depends` 是 FastAPI 的对象

```python
from fastapi import Depends
```

`Depends` 不是 Python 标准库的一部分。

它只是一个 FastAPI 提供的依赖描述对象。例如：

```python
dependency = Depends(get_db)
```

这一步不会调用 `get_db`。

它只是保存：

```text
以后如果需要这个依赖，请调用 get_db。
```

可以粗略理解为：

```python
{
    "dependency": get_db,
}
```

真正调用 `get_db` 的人是 FastAPI。

---

## 3.2 FastAPI 会分析路由函数签名

路由：

```python
@router.get("")
async def list_llm_profiles(
    service: LLMProfilesServiceDep,
):
    ...
```

FastAPI 注册路由时会读取参数：

```python
service: LLMProfilesServiceDep
```

然后查看：

```python
LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(get_llm_profiles_service),
]
```

FastAPI 得出：

```text
参数 service 的最终类型是 LLMProfilesService
获取方式是调用 get_llm_profiles_service
```

接着 FastAPI 查看：

```python
def get_llm_profiles_service(db: DbSession) -> LLMProfilesService:
    return LLMProfilesService(db)
```

又发现：

```python
db: DbSession
```

而：

```python
DbSession = Annotated[
    AsyncSession,
    Depends(get_db),
]
```

于是 FastAPI 继续向下解析。

最终形成依赖树：

```text
list_llm_profiles(service)
        ↓
get_llm_profiles_service(db)
        ↓
get_db()
        ↓
AsyncSession
```

---

## 3.3 真正的执行发生在请求阶段

依赖树建立后，并不代表依赖已经执行。

大概可以分成两个阶段：

```text
阶段一：应用启动、注册路由
    FastAPI 分析函数签名
    发现 Depends
    建立依赖关系

阶段二：收到请求
    FastAPI 根据依赖关系执行函数
    创建 DB Session
    创建 Service
    调用路由
```

因此：

```python
DbSession = Annotated[AsyncSession, Depends(get_db)]
```

在模块导入时不会打开数据库。

只有请求命中相关路由时，才会进入依赖解析。

---

## 3.4 `get_db` 为什么能返回 Session

项目中的 `get_db` 是异步生成器：

```python
async def get_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
```

FastAPI 支持 `yield` 依赖：

```text
请求开始
  -> 创建 AsyncSession
  -> yield session
  -> 执行依赖函数和路由
  -> 请求成功：commit
  -> 请求失败：rollback
  -> 最终：close
```

`get_db` 的返回注解是：

```python
AsyncIterator[AsyncSession]
```

但 FastAPI 会识别其中的 `yield` 值，因此真正注入给参数的是：

```python
AsyncSession
```

这也是为什么可以声明：

```python
DbSession = Annotated[AsyncSession, Depends(get_db)]
```

---

# 4. 完整解释 `get_llm_profiles_service`

函数是：

```python
def get_llm_profiles_service(db: DbSession) -> LLMProfilesService:
    return LLMProfilesService(db)
```

## 4.1 函数定义时

```python
db: DbSession
```

表示：

- 参数名是 `db`；
- 参数类型/依赖说明是 `DbSession`。

此时没有真实 DB 对象。

```python
-> LLMProfilesService
```

表示：

- 函数执行后返回一个 `LLMProfilesService` 实例。

此时也没有创建任何 Service。

---

## 4.2 FastAPI 调用时

FastAPI 看到 `db: DbSession`，会先解析 `DbSession`：

```python
db = 真实的 AsyncSession
```

然后调用：

```python
get_llm_profiles_service(db)
```

在函数内部：

```python
def get_llm_profiles_service(db):
    return LLMProfilesService(db)
```

这里的 `db` 已经是 FastAPI 传入的真实对象。

所以可以继续执行：

```python
LLMProfilesService(db)
```

最后返回 Service 实例。

---

## 4.3 用伪代码表示 FastAPI 的内部行为

下面不是 FastAPI 的真实源码，只是帮助理解：

```python
async def resolve_llm_profiles_service():
    # 1. 解析 DbSession，调用 get_db 得到真实 Session
    db = await resolve_db_session()

    # 2. 把 Session 传给普通工厂函数
    service = get_llm_profiles_service(db)

    # 3. 返回 Service
    return service
```

处理路由时大致等价于：

```python
async def handle_list_llm_profiles():
    service = await resolve_llm_profiles_service()

    return await list_llm_profiles(
        service=service,
    )
```

所以路由函数被 FastAPI 调用时，`service` 已经是真实对象。

---

## 4.4 为什么你在路由参数里不需要传 db

因为路由声明的是：

```python
service: LLMProfilesServiceDep
```

不是：

```python
db: DbSession
```

`db` 是 Service 创建函数的依赖，不需要暴露给路由。

关系是：

```text
路由需要 Service
Service 创建函数需要 DB
DB 由 get_db 创建
```

FastAPI 会逐层解析，路由函数只接收最终结果。

---

# 5. 直接调用和 FastAPI 调用的区别

## 5.1 FastAPI 调用

```python
@router.get("")
async def list_llm_profiles(service: LLMProfilesServiceDep):
    ...
```

FastAPI 自动完成：

```python
db = await resolve(DbSession)
service = get_llm_profiles_service(db)
await list_llm_profiles(service=service)
```

你不需要手动传参数。

---

## 5.2 普通 Python 直接调用

如果你自己直接写：

```python
get_llm_profiles_service()
```

会报错：

```text
TypeError: get_llm_profiles_service() missing 1 required positional argument: 'db'
```

因为普通调用没有 FastAPI 解析依赖。

正确的手动调用是：

```python
async with AsyncSessionLocal() as db:
    service = get_llm_profiles_service(db)
```

或者测试时传入 mock：

```python
service = get_llm_profiles_service(FakeAsyncSession())
```

---

## 5.3 直接调用路由函数

路由函数：

```python
async def list_llm_profiles(service: LLMProfilesServiceDep):
    ...
```

如果你直接调用：

```python
await list_llm_profiles()
```

也会报缺少参数。

FastAPI 正确处理时相当于：

```python
await list_llm_profiles(service=actual_service)
```

所以：

> 依赖注入只发生在 FastAPI 处理请求的调用路径中，不改变普通 Python 函数的调用规则。

---

# 6. `CurrentUserDep` 是同样的机制

定义：

```python
CurrentUserDep = Annotated[
    User,
    Depends(get_current_user),
]
```

路由：

```python
async def route(current_user: CurrentUserDep):
    ...
```

FastAPI 会解析成：

```text
current_user 的最终类型 = User
获取方式 = 调用 get_current_user
```

而 `get_current_user` 自己也有依赖：

```python
async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: DbSession,
) -> User:
    ...
```

所以完整依赖链是：

```text
CurrentUserDep
  -> get_current_user
      -> bearer_scheme
      -> DbSession
          -> get_db
              -> AsyncSession
  -> 查询用户
  -> 返回 User
```

路由最终得到：

```python
current_user: User
```

它是真实的 `User` 实例，不是 `CurrentUserDep` 这个别名本身。

---

# 7. Router 级别鉴权不会自动注入用户

下面的代码：

```python
router = APIRouter(dependencies=[Depends(get_current_user)])
```

意思是：

```text
进入这个 Router 的所有请求，
都先执行 get_current_user。
```

它的主要作用是鉴权。

但它**不会**自动向路由函数提供：

```python
current_user
```

如果路由需要用户对象，仍然要写：

```python
async def route(current_user: CurrentUserDep):
    ...
```

要区分：

```python
Depends(get_current_user)
```

和：

```python
current_user: CurrentUserDep
```

前者是“先检查登录”，后者是“把用户对象注入进函数”。

---

# 8. 同一请求中的依赖缓存

FastAPI 默认会缓存同一次请求内的相同依赖。

例如路由同时需要：

```python
service: LLMProfilesServiceDep
current_user: CurrentUserDep
```

而这两个依赖都间接依赖：

```python
get_db
```

FastAPI 默认不会为它们创建两个 DB Session，而是复用同一次 `get_db` 的结果。

可以粗略理解为：

```python
db = await get_db()  # 第一次解析
# 后续再次需要 get_db 时，直接复用
```

这样 `get_current_user` 和 `LLMProfilesService` 使用的是同一个请求级 Session。

---

# 9. 哪些是 Python 原生，哪些是 FastAPI

## 9.1 Python 原生

```python
def get_service(db: DbSession) -> Service:
    ...
```

- `def`；
- 参数；
- 默认值；
- `:` 类型注解；
- `->` 返回类型注解；
- `Annotated`；
- 类；
- 构造函数；
- 普通函数调用规则。

这些都属于 Python 或 Python 标准库。

## 9.2 FastAPI

```python
Depends(get_service)
```

- `Depends`；
- 依赖标记；
- 依赖树解析；
- 请求参数识别；
- 自动注入参数；
- `yield` 依赖的请求生命周期；
- 依赖缓存。

这些属于 FastAPI。

## 9.3 当前项目约定

```python
DbSession = Annotated[AsyncSession, Depends(get_db)]
```

- `DbSession` 这个名字；
- 把依赖别名集中放在 `deps.py`；
- `get_llm_profiles_service` 工厂函数；
- `LLMProfilesServiceDep` 命名；
- Service / Repository 分层。

这些不是 Python 或 FastAPI 强制规定的，而是当前项目的代码组织方式。

## 9.4 其他库

| 名称 | 来源 |
|---|---|
| `AsyncSession` | SQLAlchemy |
| `BaseModel` | Pydantic |
| `Base` | 当前项目的 SQLAlchemy 基类 |
| `User` | 当前项目模型 |
| `AsyncSessionLocal` | 当前项目封装的 SQLAlchemy Session 工厂 |

---

# 10. 几个容易混淆的写法

## 10.1 只有类型，没有 Depends

```python
async def route(service: LLMProfilesService):
    ...
```

FastAPI 不会因为类型叫 `LLMProfilesService` 就自动创建它。

类型本身只是说明“希望是什么”，没有说明“怎么创建”。

## 10.2 没有类型，但有 Depends

```python
async def route(
    service=Depends(get_llm_profiles_service),
):
    ...
```

FastAPI 仍然可以完成注入，因为它看到了 `Depends`。

但缺少类型会失去：

- IDE 提示；
- 静态类型检查；
- 更清晰的代码表达。

## 10.3 类型和 Depends 都写在 Annotated 中

```python
LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(get_llm_profiles_service),
]
```

这是当前项目推荐写法：

```text
类型：LLMProfilesService
来源：get_llm_profiles_service
```

## 10.4 `Depends(get_db)` 不是 `get_db()`

```python
Depends(get_db)
```

是告诉 FastAPI“以后调用 `get_db`”。

```python
get_db()
```

是立即调用 `get_db`。

在依赖声明中通常写前者。

## 10.5 `db` 是参数，`DbSession` 是类型

```python
def get_service(db: DbSession):
    ...
```

- `db` 是变量名；
- `DbSession` 是类型和依赖说明。

FastAPI 最终会把一个真实的 `AsyncSession` 赋给变量 `db`。

---

# 11. 和 JavaScript / TypeScript 的类比

TypeScript：

```ts
function getUser(userId: number) {
  return userService.get(userId)
}
```

`number` 主要是编译期类型信息。

运行时不会因为写了 `number` 就创建值，调用时仍然要传 `userId`。

FastAPI 类似，但它在运行时读取函数签名：

```python
async def route(service: LLMProfilesServiceDep):
    ...
```

FastAPI 发现 `Depends` 后，才帮你创建 Service。

可以粗略类比成：

```ts
const service = await resolve(LLMProfilesServiceDep)
await route({ service })
```

NestJS 依靠 Module、Provider 和装饰器实现自动注入。

FastAPI 更轻量，主要通过：

```python
Annotated[类型, Depends(创建函数)]
```

来描述依赖。

---

# 12. 最终心智模型

把下面两行分开看：

```python
DbSession = Annotated[
    AsyncSession,
    Depends(get_db),
]
```

读作：

> 这里最终会提供一个 `AsyncSession`，获取方式是让 FastAPI 调用 `get_db`。

```python
def get_llm_profiles_service(db: DbSession) -> LLMProfilesService:
    return LLMProfilesService(db)
```

读作：

> 这是一个普通 Python 工厂函数。FastAPI 调用它时，会先解析 `DbSession`，把真实 Session 传给 `db`，然后得到 Service。

最后记住：

```text
Python 原生：
    保存类型和元数据

FastAPI：
    读取元数据并执行依赖注入

项目代码：
    把 DB、Service、Repository 组织起来
```

所以：

> `db` 在 FastAPI 路由调用链中不需要手动传递，但函数本身仍然保留了 `db` 参数；普通 Python 调用时没有自动注入，仍然必须手动传入。


---

# 13. 本项目统一约定与常见问题

## 13.1 Service 是否需要工厂函数

当前项目统一写法：

```python
def get_xxx_service(db: DbSession) -> XxxService:
    return XxxService(db)


XxxServiceDep = Annotated[
    XxxService,
    Depends(get_xxx_service),
]
```

判断规则：

| Service 构造函数 | 推荐写法 |
|---|---|
| 没有构造参数 | 可以直接 `Depends(Service)` |
| 需要 `db: AsyncSession` | 使用工厂函数 |
| 有多个依赖（如 ConversationService） | 使用工厂函数 |
| 构造函数里写 `Depends(...)` | 能运行，但会让 Service 依赖 FastAPI，不推荐 |

原因：

- Service 保持普通 Python 类，方便单元测试和直接调用；
- DB Session 由 `get_db` 统一创建和关闭；
- 路由只声明 `service: XxxServiceDep`，不需要自己实例化。

不要直接：

```python
LLMProfilesServiceDep = Annotated[
    LLMProfilesService,
    Depends(LLMProfilesService),
]
```

因为 FastAPI 会把 `__init__(self, db: AsyncSession)` 里的 `db` 当成请求参数解析，容易看到：

```text
FastAPIError: Invalid args for response field!
```

## 13.2 Router 鉴权和当前用户是两回事

```python
router = APIRouter(dependencies=[Depends(get_current_user)])
```

只表示这个 Router 下的接口必须登录，不会自动把 `User` 放进函数参数。

需要用户数据时还要写：

```python
async def route(current_user: CurrentUserDep):
    ...
```

只需要鉴权、不需要用户对象的接口可以不写 `current_user`。

## 13.3 新增一个模块的推荐顺序

以新增模型配置模块为例：

```text
1. models/xxx.py
2. models/__init__.py 导入模型
3. Alembic migration
4. schemas/xxx.py
5. service（复杂查询再提取 repository）
6. deps.py 定义工厂函数和 XxxServiceDep
7. routes/xxx.py
8. 前端 api/xxx.ts
9. tests
10. 文档
```

顺序的原因：

1. 先确定 ORM 字段，才能生成迁移；
2. 模型必须在 `models/__init__.py` 被导入，Alembic 才能发现；
3. Schema 决定请求校验和 camelCase 响应；
4. Service 负责业务、事务和异常；
5. deps 只做对象组装；
6. Route 最后接 HTTP；
7. 前端只调用 API 模块，不直接拼请求。

当前 LLM Profile 的实际阅读顺序：

```text
backend/app/models/llm_profiles.py
backend/app/schemas/llm_profile.py
backend/app/services/llm_profiles_service.py
backend/app/api/deps.py
backend/app/api/routes/llm_profiles.py
frontend/src/api/llmProfiles.ts
frontend/src/composables/useLlmProfiles.ts
frontend/src/views/SettingsView.vue
```

## 13.4 常见错误速查

| 现象 | 原因 | 处理 |
|---|---|---|
| `Invalid args for response field ... AsyncSession` | 直接 `Depends(Service)`，构造函数有 `db: AsyncSession` | 加工厂函数 `get_xxx_service(db: DbSession)` |
| Router 已加鉴权，路由里拿不到用户 | 鉴权依赖只检查，不注入返回值 | 路由参数声明 `CurrentUserDep` |
| 普通 Python 调用 `get_xxx_service()` 报缺少 `db` | Python 不会自动执行依赖注入 | 测试或直接调用时手动传 Session |
| `db` 不需要手动传但函数里还写参数 | FastAPI 在请求阶段解析 `DbSession` 并填入 | 这是设计行为，不是重复传参 |
| 同一请求重复查询用户 | 多次声明相同依赖 | FastAPI 默认缓存同一次请求的依赖结果 |
