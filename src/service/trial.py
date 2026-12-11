"""Trial chat: execute draft config without changing the published version."""
from __future__ import annotations

import time
import uuid

from fastapi import HTTPException
from langchain_core.messages import HumanMessage

from src.config.settings import resolve_intent_recognition_mode
from src.engine.compiler import get_or_compile_graph
from src.engine.state import WorkflowState
from src.logging.structured import log_event, log_request
from src.rag.presets import resolve_rag_config
from src.storage.models import (
    ChatbotModel, LLMModel, SceneModel, get_db_session,
)


def run_trial(
    bot_id: str,
    user_id: str,
    message: str,
    user_role: str = "member",
    draft_config: dict | None = None,
    draft_scenes: list[dict] | None = None,
) -> dict:
    session = next(get_db_session())
    try:
        bot = session.query(ChatbotModel).filter_by(id=bot_id).first()
        if not bot:
            raise HTTPException(404, "Chatbot not found")

        config = dict(bot.draft_config_json or bot.config or {})
        if draft_config:
            config.update(draft_config)

        if draft_scenes:
            scenes = list(draft_scenes)
        else:
            scenes = [
                {
                    "id": s.id, "scene_id": s.id, "name": s.name,
                    "description": s.description, "system_prompt": s.system_prompt,
                    "keywords": s.keywords or [], "llm_model_id": s.llm_model_id,
                    "kb_id": s.kb_id, "is_fallback": s.is_fallback,
                }
                for s in session.query(SceneModel).filter_by(chatbot_id=bot_id).all()
            ]
        normalized_scenes = []
        for scene in scenes:
            item = dict(scene)
            item.setdefault("scene_id", item.get("id"))
            normalized_scenes.append(item)
        scenes = normalized_scenes
        if not scenes:
            raise HTTPException(400, "No scenes configured")

        models = session.query(LLMModel).filter_by(workspace_id=bot.workspace_id).all()
        llm_models = {
            m.id: {"name": m.name, "base_url": m.base_url,
                   "model_name": m.model_name, "api_key": m.api_key_encrypted}
            for m in models
        }

        sid = uuid.uuid4().hex
        session_key = f"{user_id}.{sid}"
        rag_config = resolve_rag_config(config)
        state: WorkflowState = {
            "user_id": user_id,
            "session_id": sid,
            "bot_id": bot_id,
            "messages": [HumanMessage(content=message)],
            "matched_scenes": [],
            "primary_scene": None,
            "classification_scores": {},
            "intent_recognition_mode": resolve_intent_recognition_mode(config),
            "allow_multi_intent": bool(config.get("allow_multi_intent", False)),
            "allow_multi_scene": bool(config.get("allow_multi_scene", False)),
            "allow_multi_task": bool(config.get("allow_multi_task", False)),
            "aggregation_mode": config.get("aggregation_mode", "primary_with_supplement"),
            "model_strategy": config.get("model_strategy", "fixed"),
            "model_pool": config.get("model_pool", []),
            "rag_context": "",
            "rag_sources": [],
            "rag_trace": [],
            "tool_calls": [],
            "final_response": "",
            "suggestions": [],
            "status": "ok",
            "failure_reason": None,
            "events": [],
            "_all_scenes": scenes,
            "_llm_models": llm_models,
            "_rag_config": rag_config,
            "_suggestion_enabled": bool(config.get("suggestion_enabled", False)),
            "_intent_instructions": config.get("intent_instructions", ""),
            "_handoff_keywords": config.get("handoff_keywords", []),
            "_handoff_config": config,
            "_handoff_wait_time": int(config.get("handoff_wait_time", 60) or 60),
            "_working_hours": config.get("working_hours", {"start": "09:00", "end": "18:00",
                                                           "outside_policy": "bot_continues"}),
            "_failure_policy": config.get("failure_policy", {}),
            "_user_role": user_role,
        }
        bot_config = {
            "bot_id": bot_id,
            "intent_recognition_mode": state["intent_recognition_mode"],
            "allow_multi_intent": state["allow_multi_intent"],
            "allow_multi_scene": state["allow_multi_scene"],
            "allow_multi_task": state["allow_multi_task"],
            "aggregation_mode": state["aggregation_mode"],
            "model_strategy": state["model_strategy"],
            "model_pool": state["model_pool"],
        }
        graph = get_or_compile_graph(
            f"trial_{bot_id}", (bot.config_version or 1) + 1000,
            bot_config, llm_models, scenes,
        )
        started = time.time()
        try:
            result = graph.invoke(state)
        except Exception as e:
            latency = int((time.time() - started) * 1000)
            request_id = log_request(bot_id, user_id, session_key, None, "failure", latency)
            log_event(request_id, bot_id, user_id, session_key, "failure", {"error": str(e)})
            raise HTTPException(500, f"Trial engine error: {e}")

        latency = int((time.time() - started) * 1000)
        primary = result.get("primary_scene") or {}
        events = result.get("events", [])
        request_id = log_request(
            bot_id, user_id, session_key,
            primary.get("scene_id") if isinstance(primary, dict) else None,
            result.get("status", "ok"), latency,
            model_id=result.get("_model_id"),
            tool_calls=result.get("tool_calls", []),
            rag_sources=result.get("rag_sources", []),
        )
        for evt in events:
            log_event(request_id, bot_id, user_id, session_key, evt.get("type", "unknown"), evt)

        return {
            "request_id": request_id,
            "session_id": sid,
            "response": result.get("final_response", ""),
            "matched_scene": primary.get("name") if isinstance(primary, dict) else None,
            "matched_scenes": [s.get("name") for s in result.get("matched_scenes", []) if isinstance(s, dict)],
            "intent_recognition_mode": state["intent_recognition_mode"],
            "scores": result.get("classification_scores", {}),
            "aggregation_mode": state["aggregation_mode"],
            "selected_model": result.get("_model_id"),
            "rag_sources": result.get("rag_sources", []),
            "rag_trace": result.get("rag_trace", []),
            "tool_calls": result.get("tool_calls", []),
            "status": result.get("status", "ok"),
            "suggestions": result.get("suggestions", []),
            "events": events,
        }
    finally:
        session.close()
