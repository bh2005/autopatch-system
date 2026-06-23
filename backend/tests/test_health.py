def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert "status" in body and body["status"] == "ok"


def test_docs_available(client):
    res = client.get("/api/docs")
    assert res.status_code in (200, 307, 302)
