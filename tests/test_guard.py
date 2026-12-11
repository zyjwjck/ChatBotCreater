"""Tests for guard: sensitive content, failure handling, human handoff."""
import uuid
import pytest
from src.engine.state import WorkflowState
from src.guard.sensitive import check_input_sensitive, check_output_sensitive


def _make_state(bot_id, messages=None, **overrides):
    defaults = dict(
        user_id="u1", session_id="s1", bot_id=bot_id,
        messages=messages or [], matched_scenes=[], primary_scene=None,
        classification_scores={}, allow_multi_intent=False,
        allow_multi_scene=False, allow_multi_task=False,
        model_strategy="fixed", model_pool=[], rag_context="",
        rag_sources=[], final_response="", suggestions=[],
        status="ok", failure_reason=None, events=[],
    )
    defaults.update(overrides)
    return WorkflowState(defaults)


@pytest.fixture
def auth_client(client):
    resp = client.post("/api/auth/register", json={
        "email": f"guard_{uuid.uuid4().hex[:8]}@example.com", "password": "pass"
    })
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


class TestSensitiveInput:
    def test_block_policy(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={
            "name": "sens_bot", "config": {"sensitive_words": ["暴力"], "sensitive_input_policy": "block"}
        }).json()
        state = _make_state(bot["id"], messages=[type("M", (), {"content": "这里有暴力内容"})()])
        result = check_input_sensitive(state)
        assert result["blocked"] is True
        assert "敏感" in result["response"]
        assert len(result["events"]) > 0

    def test_mask_policy(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={
            "name": "mask_bot", "config": {"sensitive_words": ["暴力"], "sensitive_input_policy": "mask"}
        }).json()
        state = _make_state(bot["id"], messages=[type("M", (), {"content": "这里有暴力内容"})()])
        result = check_input_sensitive(state)
        assert result["blocked"] is False
        assert "***" in result["response"]

    def test_no_match_passes(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={
            "name": "clean_bot", "config": {"sensitive_words": ["暴力"], "sensitive_input_policy": "block"}
        }).json()
        state = _make_state(bot["id"], messages=[type("M", (), {"content": "你好世界"})()])
        result = check_input_sensitive(state)
        assert result["blocked"] is False
        assert len(result["events"]) == 0


class TestSensitiveOutput:
    def test_output_block(self, auth_client):
        bot = auth_client.post("/api/chatbots", json={
            "name": "out_bot", "config": {"sensitive_words": ["暴力"], "sensitive_output_policy": "block"}
        }).json()
        state = _make_state(bot["id"])
        result = check_output_sensitive(state, "这里有暴力内容")
        assert result["blocked"] is True
        assert "抱歉" in result["response"]


class TestFailureHandler:
    def test_retry_then_fallback(self):
        from src.guard.failure import FailureHandler
        handler = FailureHandler({"model": {"action": "retry_then_fallback", "retries": 2,
                                             "fallback_msg": "请稍后重试"}})
        call_count = [0]
        def flaky_fn():
            call_count[0] += 1
            if call_count[0] < 3:
                raise Exception("temporary error")
            return "success"
        result = handler.execute_with_retry("model", flaky_fn)
        assert result["success"] is True
        assert result["value"] == "success"
        assert call_count[0] == 3

    def test_all_retries_fail_returns_fallback(self):
        from src.guard.failure import FailureHandler
        handler = FailureHandler({"model": {"action": "retry_then_fallback", "retries": 1,
                                             "fallback_msg": "服务不可用"}})
        result = handler.execute_with_retry("model", lambda: (_ for _ in ()).throw(Exception("fail")))
        assert result["success"] is False
        assert result["fallback"] == "服务不可用"


class TestHumanHandoff:
    def test_keyword_triggers_handoff(self, auth_client):
        from src.guard.handoff import check_handoff
        bot = auth_client.post("/api/chatbots", json={"name": "handoff_bot", "config": {}}).json()
        scene = {"scene_id": "s1", "name": "greeting", "description": "",
                 "system_prompt": "", "keywords": [], "llm_model_id": None,
                 "kb_id": None, "is_fallback": False}
        state = _make_state(
            bot["id"],
            messages=[type("M", (), {"content": "我要找人工客服"})()],
            primary_scene=scene,
            classification_scores={"s1": 0.9},
            _handoff_keywords=["人工客服"],
            _working_hours={"start": "00:00", "end": "23:59", "outside_policy": "bot_continues"},
        )
        result = check_handoff(state, scene)
        assert result["triggered"] is True
        assert "转接" in result["response"] or "人工" in result["response"]

    def test_low_confidence_triggers_handoff(self, auth_client):
        from src.guard.handoff import check_handoff
        bot = auth_client.post("/api/chatbots", json={"name": "handoff_bot2", "config": {}}).json()
        scene = {"scene_id": "s1", "name": "greeting", "description": "",
                 "system_prompt": "", "keywords": [], "llm_model_id": None,
                 "kb_id": None, "is_fallback": False}
        state = _make_state(
            bot["id"],
            messages=[type("M", (), {"content": "随便聊聊"})()],
            primary_scene=scene,
            classification_scores={"s1": 0.3},
            _handoff_keywords=[],
            _working_hours={"start": "00:00", "end": "23:59", "outside_policy": "bot_continues"},
        )
        result = check_handoff(state, scene)
        assert result["triggered"] is True