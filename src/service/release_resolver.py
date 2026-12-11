"""Resolve published/AB version for runtime requests."""
from __future__ import annotations

import hashlib

from sqlalchemy.orm import Session

from src.storage.models import (
    AbExperimentModel, BotVersionModel, ChatbotModel,
)


def _select_version(session: Session, bot: ChatbotModel, split_value: str) -> tuple[BotVersionModel | None, str | None]:
    exp = (
        session.query(AbExperimentModel)
        .filter_by(bot_id=bot.id, status="running")
        .first()
    )
    if not exp:
        if bot.published_version_id:
            return session.query(BotVersionModel).filter_by(id=bot.published_version_id).first(), None
        return None, None

    bucket = int(hashlib.sha256(f"{exp.id}:{split_value}".encode()).hexdigest(), 16) % 100
    version_id = exp.version_a_id if bucket < exp.traffic_a else exp.version_b_id
    return session.query(BotVersionModel).filter_by(id=version_id).first(), exp.id


def resolve_runtime_version(
    session: Session,
    bot: ChatbotModel,
    split_value: str,
) -> dict:
    """Return runtime config/scenes from the resolved published or AB version."""
    version, experiment_id = _select_version(session, bot, split_value)
    if version and version.bot_id == bot.id and version.workspace_id == bot.workspace_id:
        return {
            "config": dict(version.config_json or {}),
            "scenes": list(version.scenes_json or []),
            "version_id": version.id,
            "experiment_id": experiment_id,
        }
    return {
        "config": dict(bot.config or {}),
        "scenes": [],
        "version_id": bot.published_version_id,
        "experiment_id": experiment_id,
    }
