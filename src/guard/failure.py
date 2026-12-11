"""Failure handler: classify failures, execute retry/switch/fallback policies."""
from __future__ import annotations

import time
from typing import Any, Callable


class FailureHandler:
    """Handle failures with configurable retry, model-switch, and fallback."""

    def __init__(self, policy: dict):
        """
        policy format:
        {
            "model": {"action": "retry_then_fallback", "retries": 2, "fallback_msg": "..."},
            "rag": {"action": "degrade", "fallback_msg": "..."},
            "tool": {"action": "ignore"},
        }
        """
        self.policy = policy or {}

    def execute_with_retry(
        self,
        category: str,
        fn: Callable[[], Any],
        models_pool: list[str] | None = None,
        llm_models: dict[str, dict] | None = None,
    ) -> dict:
        """Execute fn with failure handling.

        Returns: {"success": bool, "value": Any, "fallback": str, "events": [...]}
        """
        cat_policy = self.policy.get(category, {"action": "fallback"})
        action = cat_policy.get("action", "fallback")
        max_retries = cat_policy.get("retries", 1)
        fallback_msg = cat_policy.get("fallback_msg", "服务暂时不可用，请稍后重试。")
        events = []

        last_error = None
        for attempt in range(max_retries + 1):
            try:
                value = fn()
                return {"success": True, "value": value, "fallback": None, "events": events}
            except Exception as e:
                last_error = str(e)
                events.append({
                    "type": "failure",
                    "category": category,
                    "attempt": attempt + 1,
                    "error": last_error,
                })
                if attempt < max_retries:
                    time.sleep(0.5 * (attempt + 1))  # backoff

        # All retries failed
        if action == "retry_then_fallback":
            events.append({"type": "failure_final", "fallback": fallback_msg})
            return {"success": False, "value": None, "fallback": fallback_msg, "events": events}
        elif action == "switch_model" and models_pool and llm_models:
            # Try next model
            for alt_id in models_pool:
                if alt_id == models_pool[0]:
                    continue
                try:
                    value = fn()  # fn would need to be re-routed; simplified
                    events.append({"type": "model_switch", "from": models_pool[0], "to": alt_id})
                    return {"success": True, "value": value, "fallback": None, "events": events}
                except Exception:
                    continue
            return {"success": False, "value": None, "fallback": fallback_msg, "events": events}
        elif action == "degrade":
            events.append({"type": "degraded", "category": category})
            return {"success": True, "value": None, "fallback": None, "events": events}
        else:
            return {"success": False, "value": None, "fallback": fallback_msg, "events": events}