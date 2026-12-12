"""Resolve embedding model config, preferring models configured in the workspace."""
from __future__ import annotations

import os


def get_embedding_config(kb_id: str | None = None, workspace_id: str | None = None) -> dict:
    """Return {base_url, api_key, model, source}.

    Priority: enabled embedding model in model management -> environment variables.
    """
    if not workspace_id and kb_id:
        from src.storage.models import KnowledgeBaseModel, get_db_session
        session = next(get_db_session())
        try:
            kb = session.query(KnowledgeBaseModel).filter_by(id=kb_id).first()
            workspace_id = kb.workspace_id if kb else None
        finally:
            session.close()

    if workspace_id:
        from src.storage.models import LLMModel, get_db_session
        session = next(get_db_session())
        try:
            model = session.query(LLMModel).filter_by(
                workspace_id=workspace_id, model_type="embedding", enabled=True
            ).first()
            if model and model.api_key_encrypted:
                return {
                    "base_url": model.base_url,
                    "api_key": model.api_key_encrypted,
                    "model": model.model_name,
                    "source": "model_management",
                }
        finally:
            session.close()

    return {
        "base_url": os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        "api_key": os.getenv("LLM_API_KEY", ""),
        "model": os.getenv("EMBEDDING_MODEL", "text-embedding-v3"),
        "source": "environment",
    }
