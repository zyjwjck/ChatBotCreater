"""Long-term memory: extract and persist per-user facts/preferences."""
from __future__ import annotations

import os

from src.storage.models import get_db_session, LongTermMemoryModel


def get_long_term_memory(user_id: str, chatbot_id: str) -> str:
    """Load all long-term memory facts for a user in a chatbot context."""
    session = next(get_db_session())
    try:
        facts = (
            session.query(LongTermMemoryModel)
            .filter_by(user_id=user_id, chatbot_id=chatbot_id)
            .order_by(LongTermMemoryModel.created_at.desc())
            .all()
        )
        if not facts:
            return ""
        return "\n".join(f"- {f.content}" for f in facts)
    finally:
        session.close()


def extract_and_save(user_id: str, chatbot_id: str, conversation_summary: str):
    """Extract facts from conversation and save to long-term memory.

    For MVP: store the summary as a fact. In production, use LLM extraction.
    """
    if not conversation_summary.strip():
        return

    session = next(get_db_session())
    try:
        fact = LongTermMemoryModel(
            user_id=user_id,
            chatbot_id=chatbot_id,
            content=conversation_summary.strip()[:500],
        )
        session.add(fact)
        session.commit()
    finally:
        session.close()


def clear_user_memory(user_id: str, chatbot_id: str):
    """Delete all long-term memory for a user (privacy control)."""
    session = next(get_db_session())
    try:
        session.query(LongTermMemoryModel).filter_by(
            user_id=user_id, chatbot_id=chatbot_id
        ).delete()
        session.commit()
    finally:
        session.close()