"""Tests for publishing: publish/unpublish, public chat, API keys, trial, analytics."""
import uuid


def _register(client, prefix):
    resp = client.post("/api/auth/register", json={
        "email": f"{prefix}_{uuid.uuid4().hex[:8]}@example.com", "password": "pass"
    })
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return token


def _bot_with_scene(client, name):
    bot = client.post("/api/chatbots", json={"name": name, "config": {}}).json()
    client.post(f"/api/chatbots/{bot['id']}/scenes", json={
        "name": "greeting", "system_prompt": "你好", "keywords": ["你好"],
        "is_fallback": True,
    })
    return bot


class TestPublish:
    def test_publish_and_unpublish(self, client):
        _register(client, "pub")
        bot = _bot_with_scene(client, "pub_bot")
        resp = client.post(f"/api/publish/{bot['id']}")
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "published"
        assert resp.json()["slug"] is not None

        resp = client.post(f"/api/unpublish/{bot['id']}")
        assert resp.status_code == 200
        assert resp.json()["status"] == "offline"

    def test_public_chat_requires_publish(self, client):
        _register(client, "pub2")
        bot = _bot_with_scene(client, "pub_bot2")
        resp = client.post(f"/api/public/chat/{bot['id']}", json={"message": "hi"})
        assert resp.status_code == 404


class TestApiKeys:
    def test_generate_and_list(self, client):
        _register(client, "key")
        bot = _bot_with_scene(client, "key_bot")
        client.post(f"/api/publish/{bot['id']}")
        resp = client.post(f"/api/chatbots/{bot['id']}/api-keys", json={"name": "test_key"})
        assert resp.status_code == 200, resp.text
        raw_key = resp.json()["key"]
        assert raw_key.startswith("cbk_")

        resp = client.get(f"/api/chatbots/{bot['id']}/api-keys")
        keys = resp.json()
        assert len(keys) >= 1
        assert "key" not in keys[0]

    def test_revoke_key(self, client):
        _register(client, "revoke")
        bot = _bot_with_scene(client, "revoke_bot")
        client.post(f"/api/publish/{bot['id']}")
        client.post(f"/api/chatbots/{bot['id']}/api-keys", json={"name": "k"})
        key_id = client.get(f"/api/chatbots/{bot['id']}/api-keys").json()[0]["id"]
        resp = client.delete(f"/api/api-keys/{key_id}")
        assert resp.status_code == 200


class TestTrial:
    def test_trial_chat(self, client):
        _register(client, "trial")
        bot = _bot_with_scene(client, "trial_bot")
        resp = client.post(f"/api/trial/{bot['id']}", json={"message": "你好"})
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "response" in data
        assert "session_id" in data
        assert "scores" in data
        assert "matched_scenes" in data


class TestAnalytics:
    def test_dashboard(self, client):
        _register(client, "dash")
        resp = client.get("/api/analytics/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_messages" in data
        assert "success_rate" in data

    def test_scene_distribution(self, client):
        _register(client, "dist")
        resp = client.get("/api/analytics/scene-distribution")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_event_breakdown(self, client):
        _register(client, "evt")
        resp = client.get("/api/analytics/events")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestRagPresets:
    def test_list_presets(self, client):
        _register(client, "rag")
        resp = client.get("/api/rag-presets")
        assert resp.status_code == 200
        presets = resp.json()
        assert "deep" in presets
        assert "standard" in presets
        assert "fast" in presets

    def test_preset_values(self):
        from src.rag.presets import get_preset
        deep = get_preset("deep")
        assert deep["chunk_size"] == 300
        assert deep["rerank"] is True
        standard = get_preset("standard")
        assert standard["chunk_size"] == 500
        assert standard["top_k"] == 5
        fast = get_preset("fast")
        assert fast["chunk_size"] == 800
        assert fast["top_k"] == 3
