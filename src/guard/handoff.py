"""Human handoff: trigger conditions + queue + working hours."""
from __future__ import annotations

from datetime import datetime, time as dtime

from src.engine.state import WorkflowState, SceneInfo
from src.config.settings import CLASSIFY_CONFIDENCE_THRESHOLD


def check_handoff(state: WorkflowState, scene: SceneInfo) -> dict:
    """Check if handoff should be triggered for this turn."""
    events = []
    scores = state.get("classification_scores", {})
    primary = state.get("primary_scene") or {}
    primary_id = primary.get("scene_id") if isinstance(primary, dict) else None

    if primary_id and scores.get(primary_id, 1.0) < CLASSIFY_CONFIDENCE_THRESHOLD:
        events.append({"type": "handoff", "reason": "low_confidence", "score": scores.get(primary_id)})
        return _handle_handoff(state, events, "low_confidence")

    handoff_keywords = state.get("_handoff_keywords", [])
    msgs = state.get("messages", [])
    user_msg = ""
    if msgs:
        last = msgs[-1]
        user_msg = last.content if hasattr(last, "content") else str(last)
    for kw in handoff_keywords:
        if kw and kw.lower() in user_msg.lower():
            events.append({"type": "handoff", "reason": "keyword", "keyword": kw})
            return _handle_handoff(state, events, "keyword")

    return {"triggered": False, "response": "", "events": []}


def _handle_handoff(state: WorkflowState, events: list[dict], reason: str) -> dict:
    working_hours = state.get("_working_hours", {}) or {}
    start = working_hours.get("start", "09:00")
    end = working_hours.get("end", "18:00")
    outside_policy = working_hours.get("outside_policy", "bot_continues")

    now = datetime.now().time()
    try:
        start_t = dtime.fromisoformat(start)
        end_t = dtime.fromisoformat(end)
        is_working = start_t <= now <= end_t
    except ValueError:
        is_working = True

    if not is_working and outside_policy != "queue":
        events.append({"type": "handoff_skipped", "reason": "outside_hours", "policy": outside_policy})
        return {"triggered": False, "response": "", "events": events}

    queue_info = _enqueue(state, reason)
    wait = int(state.get("_handoff_wait_time", 60) or 60)
    if queue_info.get("queue_id"):
        events.append({"type": "handoff_queued", "queue_id": queue_info["queue_id"], "reason": reason})

    if not is_working:
        response = "当前为非工作时间，您的请求已排队，将在下一个工作时间处理。"
    else:
        response = f"正在为您转接人工客服，预计等待约 {wait} 秒。"

    return {"triggered": True, "response": response, "events": events}


def _enqueue(state: WorkflowState, reason: str) -> dict:
    try:
        from src.storage.models import get_db_session
        from src.service.handoff_service import enqueue_handoff

        bot_id = state.get("bot_id")
        if not bot_id:
            return {}
        session = next(get_db_session())
        try:
            msgs = []
            for m in state.get("messages", [])[-5:]:
                content = m.content if hasattr(m, "content") else str(m)
                msgs.append(content)
            summary = {
                "recent_messages": msgs,
                "matched_scenes": [s.get("name") for s in state.get("matched_scenes", []) if isinstance(s, dict)],
                "primary_scene": (state.get("primary_scene") or {}).get("name")
                if isinstance(state.get("primary_scene"), dict) else None,
            }
            result = enqueue_handoff(
                session,
                bot_id=bot_id,
                user_id=state.get("user_id", "anonymous"),
                session_id=state.get("session_id", ""),
                reason=reason,
                config=state.get("_handoff_config", {}),
                summary=summary,
            )
            session.commit()
            return {"queue_id": result["id"]}
        finally:
            session.close()
    except Exception:
        return {}
