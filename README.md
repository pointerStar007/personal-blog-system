# Personal Blog System (Refactor v2)

面向产品化的个人博客系统，核心目标：

- 内容能力完整：`Markdown / HTML / RichText(HTML)` 三模式
- 编辑能力完整：后台编辑器 + 实时预览 + 媒体上传
- 信息架构完整：分类、标签、归档、搜索筛选
- 工程能力完整：模块化服务层、可扩展模型、自动化测试

## 1. 技术栈

- 后端：FastAPI
- ORM：SQLAlchemy 2.x
- DB：MySQL
- 模板：Jinja2
- 内容渲染：Markdown + Bleach
- 认证：JWT Cookie + CSRF
- 测试：pytest + TestClient

## 2. 新增能力（v2）

1. 内容系统升级
- `body_raw + content_format + content_html` 三段式存储
- Markdown 解析后进入 HTML 白名单清洗
- RichText/HTML 输入统一清洗后渲染

2. 产品信息架构
- 分类 `Category`
- 标签 `Tag`（多对多 `PostTag`）
- 归档（按年月）
- 首页筛选（关键词/分类/标签/年月）

3. 媒体管理
- `MediaAsset` 模型
- 图片/视频上传
- 生成可插入 URL
- 管理端媒体库展示

4. 后台编辑工作台
- 格式切换
- 分类标签录入
- 精选/封面设置
- 实时渲染预览

## 3. 安全设计

- SQL 注入防护：SQLAlchemy 参数化查询
- XSS 防护：渲染后 HTML 白名单清洗
- CSRF 防护：签名 Cookie + 表单 token 校验
- Cookie 安全：`HttpOnly` + `SameSite=Strict` + 可配置 `Secure`
- 安全响应头：CSP / XFO / XCTO / Referrer-Policy

## 4. 本地运行

1. 安装依赖
```bash
python -m pip install -r requirements.txt
```

2. 配置环境
```bash
copy .env.example .env
```

3. 启动
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

4. 访问
- 首页：`http://127.0.0.1:8000/`
- 注册：`http://127.0.0.1:8000/auth/register`
- 管理：`http://127.0.0.1:8000/posts/admin`

## 5. 测试

```bash
pytest -q
```

当前用例覆盖：

- 注册登录主流程
- 文章创建与渲染清洗
- 归档与筛选
- CSRF 防护
- SQL 注入登录场景拦截

## 6. 数据模型（核心）

- `users`
- `posts`
- `categories`
- `tags`
- `post_tags`
- `media_assets`

应用启动时会执行轻量 `migrate_schema`，用于兼容旧版 `posts` 字段升级。

