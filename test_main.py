import httpx
from fastapi.testclient import TestClient

import main
from storage import Storage


def make_client(tmp_path, reply="AI回复"):
    def handler(request):
        return httpx.Response(200, json={"message": {"content": reply}})

    transport = httpx.MockTransport(handler)
    main.app.state.storage = Storage(tmp_path)
    main.app.state.ollama = httpx.AsyncClient(transport=transport, base_url="http://test")
    return TestClient(main.app)


def test_create_session_generates_opening(tmp_path):
    client = make_client(tmp_path, reply="谜面:一口咬掉牛尾巴,打一字")
    resp = client.post("/api/sessions")
    assert resp.status_code == 200
    data = resp.json()
    assert data["messages"][0]["role"] == "assistant"
    assert "谜面" in data["messages"][0]["content"]


def test_list_and_get_session(tmp_path):
    client = make_client(tmp_path)
    created = client.post("/api/sessions").json()
    listed = client.get("/api/sessions").json()
    assert any(s["id"] == created["id"] for s in listed)
    detail = client.get(f"/api/sessions/{created['id']}").json()
    assert detail["id"] == created["id"]


def test_get_missing_session_404(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/sessions/nope").status_code == 404


def test_post_message_flow(tmp_path):
    client = make_client(tmp_path, reply="提示:牛没有尾巴哦")
    session = client.post("/api/sessions").json()
    resp = client.post(f"/api/sessions/{session['id']}/messages", json={"content": "午"})
    assert resp.status_code == 200
    assert resp.json()["reply"] == "提示:牛没有尾巴哦"
    detail = client.get(f"/api/sessions/{session['id']}").json()
    roles = [m["role"] for m in detail["messages"]]
    assert roles == ["assistant", "user", "assistant"]


def test_delete_session(tmp_path):
    client = make_client(tmp_path)
    session = client.post("/api/sessions").json()
    assert client.delete(f"/api/sessions/{session['id']}").status_code == 200
    assert client.get(f"/api/sessions/{session['id']}").status_code == 404


def test_ollama_error_returns_fallback(tmp_path):
    def handler(request):
        return httpx.Response(500)

    transport = httpx.MockTransport(handler)
    main.app.state.storage = Storage(tmp_path)
    main.app.state.ollama = httpx.AsyncClient(transport=transport, base_url="http://test")
    client = TestClient(main.app)
    session = client.post("/api/sessions").json()
    assert "Ollama" in session["messages"][0]["content"]


def test_serves_index(tmp_path):
    client = make_client(tmp_path)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "汉字谜盒" in resp.text
