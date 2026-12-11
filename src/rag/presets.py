"""RAG three-tier preset configurations (high / medium / low)."""
from __future__ import annotations

RAG_PRESETS = {
    "deep": {
        "label": "深度检索",
        "description": "适合复杂问答，精细分块+重排，召回质量最高",
        "chunk_size": 300,
        "chunk_overlap": 50,
        "top_k": 10,
        "bm25_top_k": 10,
        "similarity_threshold": 0.5,
        "rerank": True,
        "use_rerank": True,
    },
    "standard": {
        "label": "标准检索",
        "description": "适合大多数场景，平衡速度与质量",
        "chunk_size": 500,
        "chunk_overlap": 50,
        "top_k": 5,
        "bm25_top_k": 5,
        "similarity_threshold": 0.6,
        "rerank": False,
        "use_rerank": False,
    },
    "fast": {
        "label": "快速检索",
        "description": "适合简单 FAQ，大块少检，响应最快",
        "chunk_size": 800,
        "chunk_overlap": 100,
        "top_k": 3,
        "bm25_top_k": 3,
        "similarity_threshold": 0.7,
        "rerank": False,
        "use_rerank": False,
    },
}

DEFAULT_PRESET = "standard"


def get_preset(name: str | None) -> dict:
    return RAG_PRESETS.get(name or DEFAULT_PRESET, RAG_PRESETS[DEFAULT_PRESET])


def apply_preset_to_config(preset_name: str, overrides: dict | None = None) -> dict:
    result = dict(get_preset(preset_name))
    if overrides:
        result.update(overrides)
    return result


def resolve_rag_config(config: dict | None) -> dict:
    """Resolve preset plus per-field overrides into a flat retrieval config."""
    config = config or {}
    preset_name = config.get("rag_preset", DEFAULT_PRESET)
    resolved = apply_preset_to_config(
        preset_name,
        {k: v for k, v in config.items() if k in {
            "chunk_size", "chunk_overlap", "top_k", "bm25_top_k",
            "similarity_threshold", "rerank", "use_rerank",
        }},
    )
    resolved["rag_preset"] = preset_name
    resolved["agent_rag_enabled"] = bool(config.get("agent_rag_enabled", False))
    resolved["agent_rag_max_rounds"] = int(config.get("agent_rag_max_rounds", 2))
    resolved["agent_rag_timeout_seconds"] = float(config.get("agent_rag_timeout_seconds", 15))
    return resolved


def get_preset_names() -> list[str]:
    return list(RAG_PRESETS.keys())
