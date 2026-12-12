"""Idempotent migration: create tables, add columns, seed versions/releases."""
from __future__ import annotations

from sqlalchemy import inspect, text

from src.storage.models import (
    init_db, get_engine, get_db_session,
    WorkspaceModel, UserModel, ChatbotModel, LLMModel, KnowledgeBaseModel,
    BotVersionModel, BotReleaseModel, RagDocumentModel,
)
from src.service.auth import hash_password


def _ensure_columns(engine):
    inspector = inspect(engine)
    existing = {c["name"] for c in inspector.get_columns("chatbots")}
    for name, ddl in {
        "draft_config_json": "TEXT",
        "published_version_id": "VARCHAR(32)",
        "current_release_id": "VARCHAR(32)",
    }.items():
        if name not in existing:
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE chatbots ADD COLUMN {name} {ddl}"))
            print(f"Added chatbots.{name}")

    if "knowledge_bases" in inspector.get_table_names():
        kb_cols = {c["name"] for c in inspector.get_columns("knowledge_bases")}
        if "rag_config_json" not in kb_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE knowledge_bases ADD COLUMN rag_config_json TEXT"))
            print("Added knowledge_bases.rag_config_json")

    if "llm_models" in inspector.get_table_names():
        llm_cols = {c["name"] for c in inspector.get_columns("llm_models")}
        for name, ddl in {
            "model_type": "VARCHAR(20) DEFAULT 'llm'",
            "supports_vision": "BOOLEAN DEFAULT 0",
            "enabled": "BOOLEAN DEFAULT 1",
        }.items():
            if name not in llm_cols:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE llm_models ADD COLUMN {name} {ddl}"))
                print(f"Added llm_models.{name}")

    if "scenes" in inspector.get_table_names():
        scene_cols = {c["name"] for c in inspector.get_columns("scenes")}
        if "task_type" not in scene_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE scenes ADD COLUMN task_type VARCHAR(16) DEFAULT 'chat'"))
            print("Added scenes.task_type")
        if "keywords" in scene_cols:
            try:
                with engine.begin() as conn:
                    conn.execute(text("ALTER TABLE scenes DROP COLUMN keywords"))
                print("Dropped scenes.keywords")
            except Exception as exc:
                print(f"Could not drop scenes.keywords ({exc}); leaving column unused")

    if "request_logs" in inspector.get_table_names():
        req_cols = {c["name"] for c in inspector.get_columns("request_logs")}
        for name, ddl in {
            "version_id": "VARCHAR(32)",
            "experiment_id": "VARCHAR(32)",
            "model_id": "VARCHAR(32)",
            "tool_calls_json": "TEXT",
            "rag_sources_json": "TEXT",
        }.items():
            if name not in req_cols:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE request_logs ADD COLUMN {name} {ddl}"))
                print(f"Added request_logs.{name}")

def run_migration():
    engine = init_db()
    _ensure_columns(engine)
    session = next(get_db_session())
    try:
        ws = session.query(WorkspaceModel).first()
        if not ws:
            ws = WorkspaceModel(name="default")
            session.add(ws)
            session.flush()
            print(f"Created default workspace: {ws.id}")

        admin = session.query(UserModel).filter_by(email="admin@chatbot.local").first()
        if not admin:
            admin = UserModel(
                email="admin@chatbot.local",
                password_hash=hash_password("admin123"),
                workspace_id=ws.id,
                role="owner",
            )
            session.add(admin)
            print("Created default admin: admin@chatbot.local / admin123")

        for model in [ChatbotModel, LLMModel, KnowledgeBaseModel, RagDocumentModel]:
            for row in session.query(model).filter_by(workspace_id=None).all():
                row.workspace_id = ws.id
                print(f"Migrated {model.__tablename__} '{getattr(row, 'name', row.id)}'")

        for bot in session.query(ChatbotModel).all():
            if bot.draft_config_json is None:
                bot.draft_config_json = bot.config or {}
            version = None
            if not bot.published_version_id:
                version = BotVersionModel(
                    bot_id=bot.id,
                    workspace_id=bot.workspace_id,
                    version_no=1,
                    config_json=bot.config or {},
                    scenes_json=[
                        {
                            "id": s.id, "name": s.name, "description": s.description,
                            "system_prompt": s.system_prompt,
                            "task_type": s.task_type or "chat",
                            "llm_model_id": s.llm_model_id, "kb_id": s.kb_id,
                            "is_fallback": s.is_fallback,
                        }
                        for s in bot.scenes
                    ],
                    change_note="initial migration",
                    created_by=admin.id if admin else None,
                )
                session.add(version)
                session.flush()
                bot.published_version_id = version.id

            if bot.publish_status == "published" and not bot.current_release_id:
                release = BotReleaseModel(
                    bot_id=bot.id,
                    workspace_id=bot.workspace_id,
                    version_id=version.id if version else bot.published_version_id,
                    released_by=admin.id if admin else None,
                    is_current=True,
                    status="published",
                )
                session.add(release)
                session.flush()
                bot.current_release_id = release.id

        cleaned = 0
        for version in session.query(BotVersionModel).all():
            scenes = version.scenes_json or []
            if any(isinstance(s, dict) and "keywords" in s for s in scenes):
                version.scenes_json = [
                    {k: v for k, v in s.items() if k != "keywords"} if isinstance(s, dict) else s
                    for s in scenes
                ]
                cleaned += 1
        if cleaned:
            print(f"Removed keywords from {cleaned} version snapshots")

        session.commit()
        print("Migration complete.")
    finally:
        session.close()


if __name__ == "__main__":
    run_migration()
