from app.core.security import create_access_token

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def test_login_and_me(client, login):
    headers = login("arjun@demo.in")

    body = client.get(ME, headers=headers).json()

    assert body["email"] == "arjun@demo.in" and body["role"] == "adjuster"
    assert "password_hash" not in body


def test_login_failures_look_identical(client, seeded):
    wrong = client.post(LOGIN, json={"email": "priya@demo.in", "password": "nope"})
    unknown = client.post(LOGIN, json={"email": "ghost@demo.in", "password": "nope"})

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_validation_errors_never_echo_the_password(client, seeded):
    response = client.post(LOGIN, json={"email": "bad", "password": "s3cret-value" * 10})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "s3cret-value" not in response.text


def test_unauthenticated_requests_get_401_envelope(client, seeded):
    for headers in ({}, {"Authorization": "Bearer garbage"}):
        response = client.get(ME, headers=headers)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_expired_token_is_rejected(client, seeded):
    token = create_access_token(seeded["users"]["priya@demo.in"], "customer", expires_minutes=-1)
    assert client.get(ME, headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_for_deleted_user_is_rejected(client, seeded):
    token = create_access_token(9999, "adjuster")
    assert client.get(ME, headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_role_is_enforced_on_the_server(client, login):
    response = client.get("/api/v1/policies", headers=login("arjun@demo.in"))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
