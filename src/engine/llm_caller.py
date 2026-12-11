"""LLM caller with model strategy and auto-switch on failure."""
from __future__ import annotations

import os
from typing import Any

from src.engine.state import WorkflowState, SceneInfo
from src.config.settings import DEFAULT_BASE_URL, DEFAULT_MODEL


def _get_llm_client(model_config: dict) -> Any:
    """Create an OpenAI-compatible client from model config."""
    from openai import OpenAI
    return OpenAI(
        base_url=model_config.get("base_url", DEFAULT_BASE_URL),
        api_key=model_config.get("api_key", os.getenv("LLM_API_KEY", "")),
    )


def _resolve_model(state: WorkflowState, scene: SceneInfo,
                   model_pool: list[str], llm_models: dict[str, dict]) -> str | None:
    """Resolve which model to use based on strategy and scene config."""
    strategy = state.get("model_strategy", "fixed")

    if strategy == "by_scene" and scene.get("llm_model_id"):
        return scene["llm_model_id"]

    if strategy == "round_based" and model_pool:
        # Simple round-robin: use session_id hash to pick
        idx = hash(state.get("session_id", "")) % len(model_pool)
        return model_pool[idx]

    # Default: first in pool or scene override
    if scene.get("llm_model_id"):
        return scene["llm_model_id"]
    if model_pool:
        return model_pool[0]
    return None


def call_llm(state: WorkflowState, scene: SceneInfo, system_prompt: str) -> tuple[str, str | None, list[dict]]:
    """Call LLM with retry/switch on failure.

    Returns: (response_text, model_used, events)
    """
    from src.guard.failure import FailureHandler
    from src.storage.models import get_db_session

    model_pool = state.get("model_pool", [])
    llm_models = state.get("_llm_models", {})
    events = []

    model_id = _resolve_model(state, scene, model_pool, llm_models)
    if not model_id or model_id not in llm_models:
        # Fallback to default env config
        return _call_with_env(state, scene, system_prompt, events)

    model_config = llm_models[model_id]
    messages = [{"role": "system", "content": system_prompt}]
    for msg in state.get("messages", []):
        role = "user" if hasattr(msg, "type") and msg.type == "human" else "assistant"
        messages.append({"role": role, "content": msg.content})

    handler = FailureHandler(state.get("_failure_policy", {}))
    result = handler.execute_with_retry(
        "model",
        lambda mid=model_id, m=messages: _do_call(mid, m, model_config, system_prompt),
        models_pool=[model_pool] if model_pool else None,
        llm_models=llm_models,
    )

    if result["success"]:
        return result["value"], model_id, events
    else:
        return result.get("fallback", "抱歉，服务暂时不可用，请稍后重试。"), model_id, events + result.get("events", [])


def _do_call(model_id: str, messages: list[dict], model_config: dict, system_prompt: str) -> str:
    """Execute a single LLM call."""
    client = _get_llm_client(model_config)
    response = client.chat.completions.create(
        model=model_config.get("model_name", DEFAULT_MODEL),
        messages=messages,
        temperature=0.7,
    )
    return response.choices[0].message.content


def _call_with_env(state: WorkflowState, scene: SceneInfo,
                   system_prompt: str, events: list[dict]) -> tuple[str, None, list[dict]]:
    """Call LLM using environment-configured default model."""
    base_url = os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL)
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)
    api_key = os.getenv("LLM_API_KEY", "")

    if not api_key:
        return "未配置大模型，请设置 LLM_API_KEY 环境变量。", None, events + [{
            "type": "failure", "category": "model", "detail": "no_api_key"
        }]

    from openai import OpenAI
    client = OpenAI(base_url=base_url, api_key=api_key)
    messages = [{"role": "system", "content": system_prompt}]
    for msg in state.get("messages", []):
        role = "user" if hasattr(msg, "type") and msg.type == "human" else "assistant"
        messages.append({"role": role, "content": msg.content})

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.7,
    )
    return response.choices[0].message.content, None, events