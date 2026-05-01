# Personal Blog System

基于 FastAPI + MySQL 的个人博客系统，包含：

- 用户注册/登录/登出（Cookie + JWT）
- 管理员文章 CRUD
- 公开文章列表和详情页
- JSON API (`/posts/api/list`, `/posts/api/{slug}`)
- 基础安全防护（参数化查询、CSRF、防 XSS 清洗、安全响应头）
- pytest 自动化测试

## 1. 技术栈

- 后端: FastAPI
- 数据库: MySQL (ai_env)
- ORM: SQLAlchemy 2.x
- 模板: Jinja2
- 安全: passlib, PyJWT, bleach
- 测试: pytest + TestClient

## 2. 快速启动

1. 安装依赖

```bash
python -m pip install -r requirements.txt
```

2. 配置环境变量

```bash
copy .env.example .env
```

默认数据库连接：

`mysql+pymysql://ai_env_bot123:ai_env_bot123@127.0.0.1:3306/ai_env`

生产环境建议：

- `APP_DEBUG=false`
- `APP_COOKIE_SECURE=true`
- `APP_SECRET_KEY` 使用高强度随机值（32+ 字符）

3. 运行服务

```bash
powershell -ExecutionPolicy Bypass -File scripts/run_dev.ps1
```

或直接：

```bash
python -m uvicorn app.main:app --reload
```

## 3. 访问入口

- 首页: `http://127.0.0.1:8000/`
- 注册: `http://127.0.0.1:8000/auth/register`
- 登录: `http://127.0.0.1:8000/auth/login`
- 管理页(管理员): `http://127.0.0.1:8000/posts/admin`

## 4. 安全说明

- SQL 注入: 所有数据库访问使用 SQLAlchemy 参数化查询。
- XSS: 文章内容经过 `bleach` 白名单清洗后再渲染。
- CSRF: 所有表单 POST 需要 `csrf_token`，并校验签名 Cookie。
- Cookie: `HttpOnly` + `SameSite=Strict`。
- 安全头: CSP / X-Frame-Options / X-Content-Type-Options / Referrer-Policy。

## 5. 测试

```bash
pytest -q
```

测试覆盖：

- 注册登录主流程
- 管理员创建文章
- CSRF 拦截
- XSS 清洗
- SQL 注入场景登录拦截

## 6. 工程规划（模块化拆分）

- M1 基础架构：目录、配置、数据库连接、应用生命周期
- M2 认证系统：注册、登录、鉴权、管理员权限
- M3 博客内容：文章模型、发布流、公开 API
- M4 前端页面：列表、详情、后台管理页面
- M5 安全基线：CSRF、XSS、响应头
- M6 自动化测试：核心业务与安全回归
- M7 Git 流程：分阶段提交、远程推送与验收
