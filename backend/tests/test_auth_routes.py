from backend.app import app


def test_authentication_and_private_dashboard(client):
    app.config["REQUIRE_LOGIN"] = True
    missing = client.get("/api/dashboard")
    assert missing.status_code == 401
    created = client.post("/api/auth/register", json={"name":"First User","age":21,"language":"en","email":"first@example.com","password":"password long enough"})
    assert created.status_code == 201
    assert client.post("/api/analyze/message", json={"text":"Share OTP now", "language":"en"}).status_code == 200
    assert client.get("/api/dashboard").get_json()["messages"] == 1
    assert client.post("/api/auth/logout").status_code == 200
    assert client.post("/api/auth/login", json={"email":"demo@cybershield.local","password":"CyberShieldDemo2026!"}).status_code == 200
    assert client.get("/api/dashboard").get_json()["messages"] == 0
    assert client.post("/api/auth/logout").status_code == 200
    assert client.post("/api/auth/login", json={"email":"first@example.com","password":"password long enough"}).status_code == 200
    assert client.get("/api/dashboard").get_json()["messages"] == 1
    app.config["REQUIRE_LOGIN"] = False


def test_google_requires_real_configuration(client, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    assert client.get("/auth/google").status_code == 503


def test_fresh_visitor_sees_login_and_static_assets_and_logout_returns_login(client):
    app.config["REQUIRE_LOGIN"] = True
    try:
        assert b"Welcome back" in client.get("/").data
        assert client.get("/auth.css").status_code == 200
        assert client.get("/auth.js").status_code == 200
        assert client.post("/api/auth/login", json={"email":"demo@cybershield.local","password":"CyberShieldDemo2026!"}).status_code == 200
        assert b"Welcome back" not in client.get("/").data
        assert client.post("/api/auth/logout").status_code == 200
        assert b"Welcome back" in client.get("/").data
    finally:
        app.config["REQUIRE_LOGIN"] = False
