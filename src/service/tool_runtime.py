"""Invoke ordinary tools bound to scenes (MCP excluded)."""
from __future__ import annotations

import time

import httpx

from src.storage.models import get_db_session, ToolModel, SceneToolModel, UserModel
from src.guard.failure import FailureHandler


def _allowed(scope: dict, user_id: str, role: str) -> bool:
    scope = scope or {"type": "all", "values": []}
    kind = scope.get("type", "all")
    if kind == "all":
        return True
    values = scope.get("values", []) or []
    if kind == "user_ids":
        return user_id in values
    if kind == "roles":
        return role in values
    return False


def _call_http(tool: ToolModel, params: dict, failure_policy: dict) -> tuple[str, list[dict]]:
    handler = FailureHandler(failure_policy)

    def do_call():
        headers = dict(tool.headers_json or {})
        method = (tool.method or "GET").upper()
        resp = httpx.request(
            method,
            tool.endpoint,
            params=params if method == "GET" else None,
            json=params if method != "GET" else None,
            headers=headers,
            timeout=5,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code}")
        return resp.text[:2000]

    result = handler.execute_with_retry("tool", do_call)
    events = list(result.get("events", []))
    if result["success"]:
        return str(result["value"]), events
    return "", events


def invoke_scene_tools(state: dict, scene: dict) -> tuple[str, list[dict], list[dict]]:
    """Return (tool_context, events, tool_calls)."""
    session = next(get_db_session())
    try:
        user = (
            session.query(UserModel)
            .filter_by(id=state.get("user_id", ""))
            .first()
        )
        role = user.role if user else "member"
        bindings = (
            session.query(SceneToolModel, ToolModel)
            .join(ToolModel, SceneToolModel.tool_id == ToolModel.id)
            .filter(SceneToolModel.scene_id == scene.get("scene_id"), SceneToolModel.enabled.is_(True))
            .all()
        )
        context_parts: list[str] = []
        events: list[dict] = []
        tool_calls: list[dict] = []

        for binding, tool in bindings:
            scope = binding.permission_scope_json or {"type": "all", "values": []}
            if not _allowed(scope, state.get("user_id", ""), role):
                events.append({"type": "tool_denied", "tool_id": tool.id, "scene_id": scene.get("scene_id")})
                continue

            started = time.time()
            params = dict(binding.params_json or {})
            tool_context, tool_events = "", []
            if tool.tool_type == "http":
                tool_context, tool_events = _call_http(tool, params, binding.failure_policy_json or {})
            elif tool.tool_type == "builtin":
                tool_context = f"[Builtin tool {tool.name}] ok"
            else:
                tool_context = f"[Custom tool {tool.name}] registered"

            events.extend(tool_events)
            events.append({
                "type": "tool_call",
                "tool_id": tool.id,
                "tool_name": tool.name,
                "scene_id": scene.get("scene_id"),
                "success": bool(tool_context),
                "latency_ms": int((time.time() - started) * 1000),
            })
            tool_calls.append({"tool_id": tool.id, "name": tool.name, "success": bool(tool_context)})
            if tool_context:
                context_parts.append(f"[{tool.name} result]\n{tool_context}")

        return "\n\n".join(context_parts), events, tool_calls
    finally:
        session.close()
