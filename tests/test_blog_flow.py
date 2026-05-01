from fastapi.testclient import TestClient


def _extract_csrf(client: TestClient) -> str:
    cookie = client.cookies.get("csrf_token")
    assert cookie is not None
    return cookie.split(".", 1)[0]


def register_and_login_admin(client: TestClient) -> None:
    client.get("/auth/register")
    csrf = _extract_csrf(client)
    res = client.post(
        "/auth/register",
        data={
            "username": "admin_user",
            "email": "admin@example.com",
            "password": "StrongPass123",
            "csrf_token": csrf,
        },
        follow_redirects=False,
    )
    assert res.status_code == 303


def _form_defaults(csrf: str) -> dict[str, str]:
    return {
        "csrf_token": csrf,
        "content_format": "markdown",
        "cover_image_url": "",
        "is_featured_value": "false",
    }


def test_register_login_and_create_post(client: TestClient):
    register_and_login_admin(client)
    list_res = client.get("/posts/admin")
    assert list_res.status_code == 200
    csrf = _extract_csrf(client)
    post_res = client.post(
        "/posts/admin/new",
        data={
            "title": "First Post",
            "summary": "summary",
            "body_raw": "# Hello\\n\\n<script>alert(1)</script><p>world</p>",
            "category_name": "Tech",
            "tags": "FastAPI, Security",
            "status_value": "published",
            **dict(_form_defaults(csrf), is_featured_value="true"),
        },
        follow_redirects=False,
    )
    assert post_res.status_code == 303
    api_res = client.get("/posts/api/list")
    assert api_res.status_code == 200
    items = api_res.json()
    assert len(items) == 1
    assert "<script>" not in items[0]["content_html"]
    assert items[0]["content_format"] == "markdown"
    assert items[0]["category_name"] == "Tech"
    assert "FastAPI" in items[0]["tags"]


def test_csrf_protected_form_post(client: TestClient):
    client.get("/auth/register")
    res = client.post(
        "/auth/register",
        data={
            "username": "u1",
            "email": "u1@example.com",
            "password": "StrongPass123",
            "csrf_token": "badtoken",
        },
    )
    assert res.status_code == 403


def test_sql_injection_login_blocked(client: TestClient):
    client.get("/auth/register")
    csrf = _extract_csrf(client)
    client.post(
        "/auth/register",
        data={
            "username": "safeuser",
            "email": "safe@example.com",
            "password": "StrongPass123",
            "csrf_token": csrf,
        },
    )
    client.get("/auth/login")
    csrf = _extract_csrf(client)
    res = client.post(
        "/auth/login",
        data={
            "username": "' OR 1=1 --",
            "password": "irrelevant123",
            "csrf_token": csrf,
        },
    )
    assert res.status_code == 422 or "Invalid credentials" in res.text


def test_archive_and_filtering(client: TestClient):
    register_and_login_admin(client)
    csrf = _extract_csrf(client)
    client.post(
        "/posts/admin/new",
        data={
            "title": "Filtered Post",
            "summary": "Filtering",
            "body_raw": "Body with markdown and enough length",
            "category_name": "Backend",
            "tags": "Python, FastAPI",
            "status_value": "published",
            **_form_defaults(csrf),
        },
    )
    api = client.get("/posts/api/list?category=backend")
    assert api.status_code == 200
    items = api.json()
    assert len(items) == 1
    assert items[0]["title"] == "Filtered Post"
    archive = client.get("/posts/archive")
    assert archive.status_code == 200
