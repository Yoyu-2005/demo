from fastapi.testclient import TestClient

from app.main import app


def test_health_ok(client: TestClient):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    assert response.headers["X-Request-ID"]


def test_request_id_is_echoed_and_sanitised(client: TestClient):
    assert (
        client.get("/api/v1/health", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"] == "abc-123"
    )
    bad = client.get("/api/v1/health", headers={"X-Request-ID": "x" * 200}).headers["X-Request-ID"]
    assert bad != "x" * 200


def test_unknown_route_uses_error_envelope(client: TestClient):
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unhandled_error_does_not_leak_internals():
    def boom():
        raise RuntimeError("secret internal detail")

    app.add_api_route("/boom-for-test", boom)
    try:
        response = TestClient(app).get("/boom-for-test", headers={"Origin": "http://localhost:5173"})
    finally:
        app.router.routes.pop()

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret internal detail" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
