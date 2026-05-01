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
            "content": "<h1>Hello</h1><script>alert(1)</script><p>world</p>",
            "status_value": "published",
            "csrf_token": csrf,
        },
        follow_redirects=False,
    )
    assert post_res.status_code == 303
    api_res = client.get("/posts/api/list")
    assert api_res.status_code == 200
    items = api_res.json()
    assert len(items) == 1
    assert "<script>" not in items[0]["content_html"]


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

