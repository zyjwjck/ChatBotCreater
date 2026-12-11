"""Short-term memory: session-scoped conversation history with sliding window."""
from __future__ import annotations

from langchain_core.messages import HumanMessage, AIMessage, BaseMessage

from src.config.settings import SHORT_TERM_WINDOW
from src.storage.models import get_db_session, SessionModel, MessageModel


def _session_key(user_id: str, session_id: str) -> str:
    return f"{user_id}.{session_id}"


def get_session_messages(user_id: str, session_id: str, chatbot_id: str) -> list[BaseMessage]:
    """Load recent conversation turns for a session (sliding window)."""
    key = _session_key(user_id, session_id)
    session = next(get_db_session())
    try:
        msgs = (
            session.query(MessageModel)
            .filter_by(session_key=key)
            .order_by(MessageModel.created_at.desc())
            .limit(SHORT_TERM_WINDOW)
            .all()
        )
        msgs.reverse()
        result = []
        for m in msgs:
            role = "human" if m.role == "user" else "ai"
            result.append(HumanMessage(content=m.content) if m.role == "user"
                          else AIMessage(content=m.content))
        return result
    finally:
        session.close()


def save_message(user_id: str, session_id: str, chatbot_id: str,
                 role: str, content: str, matched_scene_id: str | None = None):
    """Persist a conversation turn to the session."""
    key = _session_key(user_id, session_id)
    # Ensure session exists
    session = next(get_db_session())
    try:
        sess = session.query(SessionModel).filter_by(id=key).first()
        if not sess:
            sess = SessionModel(id=key, user_id=user_id, session_id=session_id,
                                chatbot_id=chatbot_id)
            session.add(sess)
            session.flush()
        msg = MessageModel(
            session_key=key,
            role=role,
            content=content,
            matched_scene_id=matched_scene_id,
        )
        session.add(msg)
        session.commit()
    finally:
        session.close()