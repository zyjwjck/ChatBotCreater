"""Tests for engine: classifier, graph compilation, multi-hit."""
from src.engine.classifier import classify_intent
from src.engine.state import SceneInfo


class TestClassifier:
    def test_keyword_match_single(self):
        scenes = [SceneInfo(
            scene_id="s1", name="greeting", description="打招呼",
            system_prompt="你好", keywords=["你好", "hi"], llm_model_id=None,
            kb_id=None, is_fallback=False,
        )]
        result = classify_intent("你好啊", scenes, {})
        assert len(result["matched"]) >= 1
        assert result["matched"][0]["scene_id"] == "s1"
        assert result["status"] == "ok"

    def test_no_match_no_fallback(self):
        scenes = [SceneInfo(
            scene_id="s1", name="greeting", description="打招呼",
            system_prompt="你好", keywords=["你好"], llm_model_id=None,
            kb_id=None, is_fallback=False,
        )]
        result = classify_intent("今天天气怎么样", scenes, {})
        assert result["status"] == "fallback"
        assert result["primary"] is None

    def test_fallback_scene_used(self):
        scenes = [
            SceneInfo(scene_id="s1", name="greeting", description="打招呼",
                      system_prompt="你好", keywords=["你好"], llm_model_id=None,
                      kb_id=None, is_fallback=False),
            SceneInfo(scene_id="s2", name="default", description="兜底",
                      system_prompt="我不知道", keywords=[], llm_model_id=None,
                      kb_id=None, is_fallback=True),
        ]
        result = classify_intent("今天天气怎么样", scenes, {})
        assert result["primary"]["scene_id"] == "s2"
        assert result["status"] == "ok"

    def test_multi_keyword_higher_score(self):
        scenes = [
            SceneInfo(scene_id="s1", name="weather", description="天气",
                      system_prompt="", keywords=["天气", "下雨"], llm_model_id=None,
                      kb_id=None, is_fallback=False),
            SceneInfo(scene_id="s2", name="sports", description="运动",
                      system_prompt="", keywords=["运动"], llm_model_id=None,
                      kb_id=None, is_fallback=False),
        ]
        result = classify_intent("今天天气怎么样，适合运动吗", scenes, {})
        assert result["primary"]["scene_id"] == "s2"


class TestGraphCompilation:
    def test_compile_graph_creates_nodes(self):
        from src.engine.compiler import compile_graph
        bot_config = {"bot_id": "test", "allow_multi_intent": False,
                       "allow_multi_scene": False, "allow_multi_task": False,
                       "model_strategy": "fixed", "model_pool": []}
        scenes = [{"id": "s1", "name": "greeting", "description": "打招呼",
                    "system_prompt": "你好", "keywords": ["你好"], "is_fallback": False}]
        graph = compile_graph(bot_config, {}, scenes)
        assert graph is not None

    def test_graph_snapshot_saved(self):
        from src.engine.compiler import compile_graph
        from src.config.settings import LOG_DIR
        bot_config = {"bot_id": "snapshot_test", "allow_multi_intent": False,
                       "allow_multi_scene": False, "allow_multi_task": False,
                       "model_strategy": "fixed", "model_pool": []}
        scenes = [{"id": "s1", "name": "test", "description": "",
                    "system_prompt": "", "keywords": [], "is_fallback": True}]
        compile_graph(bot_config, {}, scenes)
        snapshots = list((LOG_DIR / "graph_snapshots").glob("snapshot_test_*.json"))
        assert len(snapshots) >= 1


class TestMemoryIsolation:
    def test_session_key_format(self):
        from src.memory.short_term import _session_key
        assert _session_key("user1", "sess1") == "user1.sess1"
        assert _session_key("user2", "sess1") != _session_key("user1", "sess1")

    def test_long_term_memory_isolation(self, client):
        resp = client.post("/api/auth/register", json={"email": "mem@example.com", "password": "pass"})
        token = resp.json()["token"]
        client.headers.update({"Authorization": f"Bearer {token}"})
        bot = client.post("/api/chatbots", json={"name": "mem_bot", "config": {}}).json()
        from src.memory.long_term import get_long_term_memory, extract_and_save
        extract_and_save("userA", bot["id"], "UserA likes apples")
        extract_and_save("userB", bot["id"], "UserB likes bananas")
        memA = get_long_term_memory("userA", bot["id"])
        memB = get_long_term_memory("userB", bot["id"])
        assert "apples" in memA
        assert "bananas" in memB
        assert "bananas" not in memA
        assert "apples" not in memB