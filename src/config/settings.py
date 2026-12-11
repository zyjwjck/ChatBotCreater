"""Central configuration: paths, defaults, and environment-driven overrides."""
from __future__ import annotations

import os
from pathlib import Path

# Project root (two levels up from this file: src/config/settings.py)
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Log directory — must be F:\open_source_project\ChatBotCreater\log
LOG_DIR = PROJECT_ROOT / "log"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Data directory for knowledge base indexes, uploads, etc.
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# SQLite database path
DB_PATH = PROJECT_ROOT / "data" / "chatbot.db"

# FAISS index directory
FAISS_DIR = PROJECT_ROOT / "data" / "faiss_indexes"
FAISS_DIR.mkdir(parents=True, exist_ok=True)

# Demo static files
DEMO_DIR = PROJECT_ROOT / "src" / "service" / "static"

# Default LLM settings (override via env)
DEFAULT_BASE_URL = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
DEFAULT_MODEL = os.getenv("LLM_MODEL", "qwen-plus")
DEFAULT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")

# RAG best-practice defaults
RAG_DEFAULTS = {
    "chunk_size": 500,
    "chunk_overlap": 50,
    "top_k": 5,
    "similarity_threshold": 0.6,
    "bm25_top_k": 5,
    "use_rerank": False,
}

# Short-term memory window
SHORT_TERM_WINDOW = 10  # number of recent turns to keep in full

# Classification confidence threshold for human handoff
CLASSIFY_CONFIDENCE_THRESHOLD = 0.5

# Intent recognition mode: a chatbot classifies user messages against N intent
# templates (scenes) in one of two explicit ways:
#   single - mutually exclusive, only the best-matching intent is recognized
#   multi  - multiple intents may be recognized and their answers aggregated
INTENT_RECOGNITION_MODES = ("single", "multi")
DEFAULT_INTENT_RECOGNITION_MODE = "single"


def resolve_intent_recognition_mode(config: dict) -> str:
    """Resolve intent recognition mode from config, with legacy flag fallback.

    Legacy configs used allow_multi_intent / allow_multi_scene / allow_multi_task.
    They are treated as 'multi' when any is true, otherwise 'single'.
    """
    mode = config.get("intent_recognition_mode")
    if mode in INTENT_RECOGNITION_MODES:
        return mode
    if any(
        config.get(flag)
        for flag in ("allow_multi_intent", "allow_multi_scene", "allow_multi_task")
    ):
        return "multi"
    return DEFAULT_INTENT_RECOGNITION_MODE