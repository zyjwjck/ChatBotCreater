"""Tests for chatbot management: CRUD, validation, scene management."""
import uuid
import pytest


@pytest.fixture
def auth_client(client):
    """Client with valid JWT token registered."""
    email = f"bot_{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post("/api/auth/register", json={"email": email, "password": "pass"})
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


class TestChatbotCRUD:
    def test_create_chatbot(self, auth_client):
        resp = auth_client.post("/api/chatbots", json={
            "name": "test_bot", "description": "A test bot", "config": {}
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "test_bot"
        assert "id" in data

    def test_duplicate_name_rejected(self, auth_client):
        auth_client.post("/api/chatbots", json={"name": "dup_bot", "config": {}})
        resp = auth_client.post("/api/chatbots", json={"name": "dup_bot", "config": {}})
        assert resp.status_code == 400

    def test_list_chatbots(self, auth_client):
        auth_client.post("/api/chatbots", json={"name": "list_bot_1", "config": {}})
        auth_client.post("/api/chatbots", json={"name": "list_bot_2", "config": {}})
        resp = auth_client.get("/api/chatbots")
        assert resp.status_code == 200
        bots = resp.json()
        assert len(bots) >= 2

    def test_delete_chatbot(self, auth_client):
        create = auth_client.post("/api/chatbots", json={"name": "del_bot", "config": {}})
        bot_id = create.json()["id"]
        resp = auth_client.delete(f"/api/chatbots/{bot_id}")
        assert resp.status_code == 200
        resp = auth_client.get("/api/chatbots")
        assert all(b["id"] != bot_id for b in resp.json())


class TestSceneManagement:
    def test_create_scene(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "scene_bot", "config": {}}).json()
        resp = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "greeting", "description": "打招呼", "system_prompt": "你好！",
            "is_fallback": False,
        })
        assert resp.status_code == 200
        assert resp.json()["name"] == "greeting"

    def test_duplicate_scene_name_rejected(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "dup_scene_bot", "config": {}}).json()
        auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={"name": "s1", "system_prompt": ""})
        resp = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={"name": "s1", "system_prompt": ""})
        assert resp.status_code == 400

    def test_scene_references_unknown_llm_rejected(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "llm_ref_bot", "config": {}}).json()
        resp = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "s1", "system_prompt": "", "llm_model_id": "nonexistent_model_id",
        })
        assert resp.status_code == 400

    def test_task_type_defaults_to_chat_and_persists(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "task_type_bot", "config": {}}).json()
        created = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "chat_intent", "description": "普通对话", "system_prompt": "",
        })
        assert created.status_code == 200
        scenes = auth_client.get(f"/api/chatbots/{bot['id']}/scenes").json()
        assert scenes[0]["task_type"] == "chat"

        rag = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "rag_intent", "description": "知识检索", "system_prompt": "",
            "task_type": "rag",
        })
        assert rag.status_code == 200
        scenes = auth_client.get(f"/api/chatbots/{bot['id']}/scenes").json()
        rag_scene = next(s for s in scenes if s["name"] == "rag_intent")
        assert rag_scene["task_type"] == "rag"

    def test_invalid_task_type_rejected(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "bad_task_bot", "config": {}}).json()
        resp = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={
            "name": "s1", "task_type": "invalid",
        })
        assert resp.status_code == 400

    def test_max_ten_intents_enforced(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={"name": "limit_bot", "config": {}}).json()
        for i in range(10):
            resp = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={"name": f"intent_{i}"})
            assert resp.status_code == 200
        resp = auth_client.post(f"/api/chatbots/{bot['id']}/scenes", json={"name": "intent_11"})
        assert resp.status_code == 400
        assert "10" in resp.json()["detail"]


class TestLLMModelManagement:
    def test_create_model(self, auth_client):
        resp = auth_client.post("/api/models", json={
            "name": "test_model", "base_url": "http://localhost:8000/v1",
            "model_name": "qwen-plus", "api_key": "sk-test",
        })
        assert resp.status_code == 200
        assert resp.json()["name"] == "test_model"

    def test_list_models_hides_api_key(self, auth_client):
        auth_client.post("/api/models", json={
            "name": "key_model", "base_url": "http://localhost:8000/v1",
            "model_name": "qwen-plus", "api_key": "sk-secret-key",
        })
        resp = auth_client.get("/api/models")
        models = resp.json()
        for m in models:
            assert "api_key" not in m
            assert "api_key_encrypted" not in m


class TestKBManagement:
    def test_create_kb(self, auth_client):
        resp = auth_client.post("/api/knowledge-bases", json={
            "name": "test_kb", "description": "Test KB", "access_scope": {"type": "all", "values": []},
        })
        assert resp.status_code == 200
        assert resp.json()["name"] == "test_kb"

    def test_kb_with_scope(self, auth_client):
        resp = auth_client.post("/api/knowledge-bases", json={
            "name": "scoped_kb", "access_scope": {"type": "user_ids", "values": ["user1", "user2"]},
        })
        assert resp.status_code == 200
        resp = auth_client.get("/api/knowledge-bases")
        kbs = resp.json()
        scoped = [k for k in kbs if k["name"] == "scoped_kb"]
        assert len(scoped) == 1
        assert scoped[0]["access_scope"]["type"] == "user_ids"

    def test_kb_scope_string_options(self, auth_client):
        cases = [
            ("scope_all_kb", "all", "all"),
            ("scope_admin_kb", "admin", "roles"),
            ("scope_private_kb", "private", "user_ids"),
        ]
        for name, option, expected_type in cases:
            resp = auth_client.post("/api/knowledge-bases", json={
                "name": name, "access_scope": option,
            })
            assert resp.status_code == 200, resp.text
        kbs = {k["name"]: k for k in auth_client.get("/api/knowledge-bases").json()}
        assert kbs["scope_all_kb"]["access_scope"]["type"] == "all"
        assert kbs["scope_admin_kb"]["access_scope"]["type"] == "roles"
        assert "admin" in kbs["scope_admin_kb"]["access_scope"]["values"]
        assert kbs["scope_private_kb"]["access_scope"]["type"] == "user_ids"
        assert len(kbs["scope_private_kb"]["access_scope"]["values"]) == 1