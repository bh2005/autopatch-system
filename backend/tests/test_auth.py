def test_login_admin(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    body = res.json()
    assert "access_token" in body and body["token_type"] == "bearer"
