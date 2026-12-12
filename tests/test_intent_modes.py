"""Tests for explicit intent recognition modes: single vs multi."""
import json
from unittest.mock import MagicMock, patch

from src.config.settings import resolve_intent_recognition_mode
from src.engine.classifier import classify_intent
from src.engine.compiler import _route_after_classify
from src.engine.state import SceneInfo


def _scenes() -> list[SceneInfo]:
    return [
        SceneInfo(
            scene_id="s1", name="weather", description="天气查询",
            system_prompt="", is_fallback=False,
        ),
        SceneInfo(
            scene_id="s2", name="sports", description="运动咨询",
            system_prompt="", is_fallback=False,
        ),
        SceneInfo(
            scene_id="s3", name="default", description="兜底",
            system_prompt="", is_fallback=True,
        ),
    ]


def _classify_with_llm(message, scenes, state, matches: dict) -> dict:
    """Classify with a mocked LLM response."""
    llm_response = MagicMock()
    llm_response.choices = [MagicMock()]
    llm_response.choices[0].message.content = json.dumps(matches)
    client = MagicMock()
    client.chat.completions.create.return_value = llm_response
    with patch("os.getenv", return_value="test-key"), \
         patch("openai.OpenAI", return_value=client):
        return classify_intent(message, scenes, state)


class TestIntentRecognitionModeResolution:
    def test_default_is_single(self):
        assert resolve_intent_recognition_mode({}) == "single"

    def test_explicit_mode_wins(self):
        assert resolve_intent_recognition_mode({
            "intent_recognition_mode": "single", "allow_multi_scene": True,
        }) == "single"
        assert resolve_intent_recognition_mode({"intent_recognition_mode": "multi"}) == "multi"

    def test_legacy_flags_map_to_multi(self):
        assert resolve_intent_recognition_mode({"allow_multi_scene": True}) == "multi"
        assert resolve_intent_recognition_mode({"allow_multi_intent": True}) == "multi"
        assert resolve_intent_recognition_mode({"allow_multi_task": True}) == "multi"


class TestClassifierModes:
    def test_single_mode_recognizes_only_one_intent(self):
        result = _classify_with_llm(
            "今天天气怎么样，适合运动吗", _scenes(),
            {"intent_recognition_mode": "single"},
            {"matches": [
                {"scene_id": "s1", "confidence": 0.9},
                {"scene_id": "s2", "confidence": 0.8},
            ]},
        )
        assert result["mode"] == "single"
        assert len(result["matched"]) == 1
        assert result["matched"][0]["scene_id"] == "s1"

    def test_multi_mode_recognizes_all_qualified_intents(self):
        result = _classify_with_llm(
            "今天天气怎么样，适合运动吗", _scenes(),
            {"intent_recognition_mode": "multi"},
            {"matches": [
                {"scene_id": "s1", "confidence": 0.9},
                {"scene_id": "s2", "confidence": 0.8},
            ]},
        )
        assert result["mode"] == "multi"
        assert {s["scene_id"] for s in result["matched"]} == {"s1", "s2"}

    def test_legacy_config_uses_multi_mode(self):
        result = _classify_with_llm(
            "今天天气怎么样，适合运动吗", _scenes(), {"allow_multi_scene": True},
            {"matches": [
                {"scene_id": "s1", "confidence": 0.9},
                {"scene_id": "s2", "confidence": 0.8},
            ]},
        )
        assert result["mode"] == "multi"
        assert len(result["matched"]) == 2

    def test_llm_scores_are_reported(self):
        result = _classify_with_llm(
            "今天天气怎么样，适合运动吗", _scenes(),
            {"intent_recognition_mode": "multi"},
            {"matches": [
                {"scene_id": "s1", "confidence": 0.9},
                {"scene_id": "s2", "confidence": 0.8},
            ]},
        )
        assert 0 < result["scores"]["s1"] <= 1
        assert 0 < result["scores"]["s2"] <= 1
        assert result["classification_source"] == "llm"

    def test_low_confidence_marks_handoff(self):
        result = _classify_with_llm(
            "模糊的问题", _scenes(), {"intent_recognition_mode": "single"},
            {"scene_id": "s1", "confidence": 0.2},
        )
        assert result["status"] == "handoff"

    def test_no_match_uses_fallback_in_both_modes(self):
        for mode in ("single", "multi"):
            result = classify_intent("完全不相关", _scenes(), {"intent_recognition_mode": mode})
            assert result["primary"]["scene_id"] == "s3"
            assert len(result["matched"]) == 1
            assert result["classification_source"] == "none"


class TestRoutingByMode:
    def _state(self, **extra):
        return {
            "status": "ok",
            "primary_scene": {"scene_id": "s1"},
            "matched_scenes": [{"scene_id": "s1"}, {"scene_id": "s2"}],
            **extra,
        }

    def test_single_routes_to_only_primary_scene(self):
        assert _route_after_classify(
            self._state(intent_recognition_mode="single")
        ) == "scene_s1"

    def test_multi_routes_to_aggregation_node(self):
        assert _route_after_classify(
            self._state(intent_recognition_mode="multi")
        ) == "multi_scene"

    def test_legacy_flag_routes_to_multi(self):
        assert _route_after_classify(self._state(allow_multi_scene=True)) == "multi_scene"


class FakeSession:
    def query(self, *args):
        return self

    def filter_by(self, **kwargs):
        return self

    def first(self):
        return None


class TestConfigValidation:
    def test_invalid_mode_is_rejected(self):
        from src.service.versioning import validate_config
        errors = validate_config(
            {"intent_recognition_mode": "wrong"},
            [{"name": "s1"}],
            FakeSession(),
            "ws",
        )
        assert any("intent_recognition_mode" in error for error in errors)

    def test_valid_modes_are_accepted(self):
        from src.service.versioning import validate_config
        for mode in ("single", "multi"):
            errors = validate_config(
                {"intent_recognition_mode": mode},
                [{"name": "s1"}],
                FakeSession(),
                "ws",
            )
            assert errors == []

    def test_at_least_one_scene_is_required(self):
        from src.service.versioning import validate_config
        errors = validate_config({}, [], FakeSession(), "ws")
        assert any("intent" in error.lower() for error in errors)


class TestSemanticClassification:
    def test_llm_decision_is_authoritative(self):
        """LLM semantic classification chooses the matching intent."""
        scenes = [
            SceneInfo(
                scene_id="s1", name="天气", description="查询天气",
                system_prompt="", is_fallback=False,
            ),
            SceneInfo(
                scene_id="s2", name="运动", description="运动相关",
                system_prompt="", is_fallback=False,
            ),
        ]

        llm_response = MagicMock()
        llm_response.choices = [MagicMock()]
        llm_response.choices[0].message.content = (
            '{"scene_id": "天气", "confidence": 0.9}'
        )
        client = MagicMock()
        client.chat.completions.create.return_value = llm_response

        with patch("os.getenv", return_value="test-key"), \
             patch("openai.OpenAI", return_value=client):
            result = classify_intent(
                "今天天气怎么样", scenes, {"intent_recognition_mode": "single"}
            )

        assert result["classification_source"] == "llm"
        assert result["primary"]["scene_id"] == "s1"
        assert "s2" not in result["scores"]

    def test_unavailable_llm_falls_back_to_fallback_scene(self):
        result = classify_intent(
            "今天天气怎么样，适合运动吗", _scenes(),
            {"intent_recognition_mode": "multi"},
        )
        assert result["classification_source"] == "none"
        assert result["primary"]["scene_id"] == "s3"
