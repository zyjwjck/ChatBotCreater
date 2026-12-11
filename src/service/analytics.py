"""Analytics API: metrics, filters, trends, replay and export."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.storage.models import (
    get_db_session, RequestLogModel, EventModel, ChatbotModel,
    UserModel,
)

RANGES = {
    "today": 1,
    "yesterday": 2,
    "7d": 7,
    "30d": 30,
}


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise HTTPException(400, f"Invalid date: {value}")


def _range_bounds(time_range: str, start_date: str | None, end_date: str | None):
    now = datetime.utcnow()
    if time_range == "custom":
        start = _parse_date(start_date) or now - timedelta(days=7)
        end = _parse_date(end_date) or now
        return start, end
    if time_range == "yesterday":
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = end - timedelta(days=1)
        return start, end
    days = RANGES.get(time_range, 7)
    return now - timedelta(days=days), now


def _workspace_id(session: Session, user_id: str) -> str:
    user = session.query(UserModel).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    return user.workspace_id


def _base_query(session: Session, workspace_id: str, bot_id: str | None,
                time_range: str, start_date: str | None, end_date: str | None,
                scene_id: str | None, model_id: str | None,
                status: str | None, event_type: str | None):
    start, end = _range_bounds(time_range, start_date, end_date)
    q = (
        session.query(RequestLogModel)
        .join(ChatbotModel, RequestLogModel.chatbot_id == ChatbotModel.id)
        .filter(ChatbotModel.workspace_id == workspace_id)
        .filter(RequestLogModel.created_at >= start)
        .filter(RequestLogModel.created_at <= end)
    )
    if bot_id:
        q = q.filter(RequestLogModel.chatbot_id == bot_id)
    if scene_id:
        q = q.filter(RequestLogModel.matched_scene_id == scene_id)
    if model_id:
        q = q.filter(RequestLogModel.model_id == model_id)
    if status:
        q = q.filter(RequestLogModel.status == status)
    if event_type:
        request_ids = [
            r[0] for r in session.query(EventModel.request_id)
            .filter(EventModel.event_type == event_type).all()
        ]
        q = q.filter(RequestLogModel.request_id.in_(request_ids))
    return q


def get_dashboard(user_id: str, time_range: str = "7d", bot_id: str | None = None,
                  scene_id: str | None = None, model_id: str | None = None,
                  status: str | None = None, event_type: str | None = None,
                  start_date: str | None = None, end_date: str | None = None) -> dict:
    session = next(get_db_session())
    try:
        logs = _base_query(
            session, _workspace_id(session, user_id), bot_id, time_range,
            start_date, end_date, scene_id, model_id, status, event_type,
        ).all()
        total = len(logs)
        success = sum(1 for log in logs if log.status == "ok")
        failures = sum(1 for log in logs if log.status == "failure")
        return {
            "total_messages": total,
            "unique_users": len({log.user_id for log in logs}),
            "avg_latency_ms": int(sum(log.latency_ms for log in logs) / total) if total else 0,
            "success_rate": round(success / total, 4) if total else 0,
            "failure_count": failures,
            "time_range": time_range,
        }
    finally:
        session.close()


def get_scene_distribution(user_id: str, time_range: str = "7d", bot_id: str | None = None,
                           scene_id: str | None = None, model_id: str | None = None,
                           status: str | None = None, event_type: str | None = None,
                           start_date: str | None = None, end_date: str | None = None) -> list[dict]:
    session = next(get_db_session())
    try:
        logs = _base_query(
            session, _workspace_id(session, user_id), bot_id, time_range,
            start_date, end_date, scene_id, model_id, status, event_type,
        ).all()
        counts: dict[str, int] = {}
        for log in logs:
            key = log.matched_scene_id or "unmatched"
            counts[key] = counts.get(key, 0) + 1
        total = sum(counts.values()) or 1
        return [{"scene_id": k, "count": v, "percentage": round(v / total, 4)}
                for k, v in sorted(counts.items(), key=lambda x: -x[1])]
    finally:
        session.close()


def get_event_breakdown(user_id: str, time_range: str = "7d", bot_id: str | None = None,
                        event_type: str | None = None,
                        start_date: str | None = None, end_date: str | None = None) -> list[dict]:
    session = next(get_db_session())
    try:
        ws = _workspace_id(session, user_id)
        start, end = _range_bounds(time_range, start_date, end_date)
        q = (
            session.query(EventModel.event_type, func.count(EventModel.id))
            .join(ChatbotModel, EventModel.chatbot_id == ChatbotModel.id)
            .filter(ChatbotModel.workspace_id == ws)
            .filter(EventModel.created_at >= start)
            .filter(EventModel.created_at <= end)
            .group_by(EventModel.event_type)
        )
        if bot_id:
            q = q.filter(EventModel.chatbot_id == bot_id)
        if event_type:
            q = q.filter(EventModel.event_type == event_type)
        return [{"event_type": r[0], "count": r[1]} for r in q.all()]
    finally:
        session.close()


def get_trend(user_id: str, metric: str = "messages", time_range: str = "7d",
              bot_id: str | None = None, start_date: str | None = None,
              end_date: str | None = None) -> list[dict]:
    session = next(get_db_session())
    try:
        logs = _base_query(
            session, _workspace_id(session, user_id), bot_id, time_range,
            start_date, end_date, None, None, None, None,
        ).all()
        buckets: dict[str, list[RequestLogModel]] = {}
        for log in logs:
            day = log.created_at.date().isoformat()
            buckets.setdefault(day, []).append(log)
        result = []
        for day in sorted(buckets):
            rows = buckets[day]
            if metric == "latency":
                value = int(sum(r.latency_ms for r in rows) / len(rows))
            elif metric == "success_rate":
                value = round(sum(1 for r in rows if r.status == "ok") / len(rows), 4)
            elif metric == "failures":
                value = sum(1 for r in rows if r.status == "failure")
            else:
                value = len(rows)
            result.append({"date": day, "value": value})
        return result
    finally:
        session.close()


def get_request_details(user_id: str, time_range: str = "7d", bot_id: str | None = None,
                        scene_id: str | None = None, model_id: str | None = None,
                        status: str | None = None, event_type: str | None = None,
                        start_date: str | None = None, end_date: str | None = None,
                        limit: int = 100) -> list[dict]:
    session = next(get_db_session())
    try:
        logs = _base_query(
            session, _workspace_id(session, user_id), bot_id, time_range,
            start_date, end_date, scene_id, model_id, status, event_type,
        ).order_by(RequestLogModel.created_at.desc()).limit(limit).all()
        return [_serialize_log(log) for log in logs]
    finally:
        session.close()


def get_replay(user_id: str, request_id: str) -> dict:
    session = next(get_db_session())
    try:
        ws = _workspace_id(session, user_id)
        log = session.query(RequestLogModel).filter_by(request_id=request_id).first()
        if not log:
            raise HTTPException(404, "Request not found")
        bot = session.query(ChatbotModel).filter_by(id=log.chatbot_id).first()
        if not bot or bot.workspace_id != ws:
            raise HTTPException(403, "Not your workspace")
        events = session.query(EventModel).filter_by(request_id=request_id).all()
        return {
            "request": _serialize_log(log),
            "events": [{"type": e.event_type, "detail": e.detail, "at": str(e.created_at)} for e in events],
        }
    finally:
        session.close()


def export_csv(user_id: str, **kwargs) -> str:
    rows = get_request_details(user_id, **kwargs)
    if not rows:
        return ""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def _serialize_log(log: RequestLogModel) -> dict:
    return {
        "request_id": log.request_id,
        "chatbot_id": log.chatbot_id,
        "user_id": log.user_id,
        "session_id": log.session_id,
        "matched_scene_id": log.matched_scene_id,
        "status": log.status,
        "latency_ms": log.latency_ms,
        "version_id": log.version_id,
        "experiment_id": log.experiment_id,
        "model_id": log.model_id,
        "tool_calls": log.tool_calls_json or [],
        "rag_sources": log.rag_sources_json or [],
        "created_at": str(log.created_at),
    }


def get_bot_list_for_user(user_id: str) -> list[dict]:
    session = next(get_db_session())
    try:
        ws = _workspace_id(session, user_id)
        bots = session.query(ChatbotModel).filter_by(workspace_id=ws).all()
        return [{"id": b.id, "name": b.name, "publish_status": b.publish_status}
                for b in bots]
    finally:
        session.close()
