"""Tests for chat service: API, feedback, logging."""
import time
import uuid
import pytest


@pytest.fixture
def auth_client(client):
    resp = client.post("/api/auth/register", json={
        "email": f"chat_{uuid.uuid4().hex[:8]}@example.com", "password": "pass"
    })
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


class TestChatAPI:
    def test_chat_with_scene(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "chat_bot", "config": {}}).json()
        scene_resp = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "greeting", "system_prompt": "你是助手", "keywords": ["你好"], "is_fallback": True,
        })
        assert scene_resp.status_code == 200
        resp = auth_client.post("/api/chat", json={
            "chatbot_id": bot["id"], "user_id": "test_user", "message": "你好",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "response" in data
        assert "session_id" in data

    def test_chat_creates_session(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "sess_bot", "config": {}}).json()
        auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "default", "system_prompt": "你好", "is_fallback": True,
        })
        resp = auth_client.post("/api/chat", json={
            "chatbot_id": bot["id"], "user_id": "sess_user", "message": "测试",
        })
        assert resp.status_code == 200
        assert "session_id" in resp.json()

    def test_chatbot_not_found(self, auth_client):
        resp = auth_client.post("/api/chat", json={
            "chatbot_id": "nonexistent", "user_id": "u1", "message": "hi",
        })
        assert resp.status_code == 404

    def test_chatbot_no_scenes(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "empty_bot", "config": {}}).json()
        resp = auth_client.post("/api/chat", json={
            "chatbot_id": bot["id"], "user_id": "u1", "message": "hi",
        })
        assert resp.status_code == 400


class TestFeedback:
    def test_create_feedback(self, auth_client):
        resp = auth_client.post("/api/feedback", json={
            "message_id": "msg_1", "user_id": "u1", "session_key": "u1.s1", "rating": 1,
        })
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    def test_get_feedback(self, auth_client):
        post_resp = auth_client.post("/api/feedback", json={
            "message_id": "msg_2", "user_id": "u1", "session_key": "u1.s1", "rating": -1,
        })
        assert post_resp.status_code == 200, f"POST failed: {post_resp.text}"
        resp = auth_client.get("/api/feedback/msg_2")
        assert resp.status_code == 200, f"GET failed: {resp.text}"
        data = resp.json()
        assert len(data) >= 1
        assert data[0]["rating"] == -1


class TestLogging:
    def test_request_logged(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "log_bot", "config": {}}).json()
        auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "default", "system_prompt": "你好", "is_fallback": True,
        })
        resp = auth_client.post("/api/chat", json={
            "chatbot_id": bot["id"], "user_id": "log_user", "message": "测试日志",
        })
        assert resp.status_code == 200
        request_id = resp.json()["request_id"]
        assert request_id is not None

        from src.storage.models import get_db_session, RequestLogModel
        session = next(get_db_session())
        try:
            log = session.query(RequestLogModel).filter_by(request_id=request_id).first()
            assert log is not None
            assert log.chatbot_id == bot["id"]
            assert log.user_id == "log_user"
        finally:
            session.close()

    def test_event_recorded(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={
            "name": "event_bot",
            "config": {"sensitive_words": ["暴力"], "sensitive_input_policy": "block"}
        }).json()
        auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "default", "system_prompt": "你好", "is_fallback": True,
        })
        resp = auth_client.post("/api/chat", json={
            "chatbot_id": bot["id"], "user_id": "event_user", "message": "这里有暴力内容",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert any(e.get("type") == "sensitive_input" for e in data.get("events", []))