"""RAG retrieval: presets, hybrid search, access scope, agent-rag and rerank."""
from __future__ import annotations

import os
import time
from typing import Any

from src.engine.state import WorkflowState
from src.rag.presets import resolve_rag_config


def retrieve_rag_context(state: WorkflowState, kb_id: str) -> tuple[str, list[dict]]:
    result = retrieve_debug(state, kb_id)
    return result["context"], result["sources"]


def retrieve_debug(state: WorkflowState, kb_id: str) -> dict:
    """Retrieve context plus transparent score/source details."""
    from src.storage.models import get_db_session, KnowledgeBaseModel, UserModel

    cfg = resolve_rag_config(state.get("_rag_config") or {})
    if not _check_access(state, kb_id):
        return {"context": "", "sources": [], "trace": [], "reason": "access_denied"}

    query = state["messages"][-1].content if state.get("messages") else ""
    trace: list[dict] = []
    queries = [query]
    sources: list[dict] = []

    max_rounds = cfg["agent_rag_max_rounds"] if cfg.get("agent_rag_enabled") else 1
    timeout_seconds = float(cfg.get("agent_rag_timeout_seconds", 15))
    started = time.monotonic()
    for round_no in range(1, max_rounds + 1):
        if time.monotonic() - started > timeout_seconds:
            trace.append({"round": round_no, "query": queries[-1], "count": 0,
                          "sufficient": False, "timeout": True})
            sources = []
            break
        current_query = queries[-1]
        round_sources = _retrieve_once(current_query, kb_id, cfg)
        best_score = max((s.get("final_score", 0) for s in round_sources), default=0.0)
        sufficient = bool(round_sources) and (
            best_score >= cfg["similarity_threshold"] or len(round_sources) >= cfg["top_k"]
        )
        trace.append({
            "round": round_no,
            "query": current_query,
            "count": len(round_sources),
            "best_score": round(best_score, 4),
            "sufficient": sufficient,
        })
        sources = round_sources
        if sufficient or round_no >= max_rounds:
            break
        queries.append(_rewrite_query(query, round_sources))
        sources = []

    if cfg.get("rerank") or cfg.get("use_rerank"):
        for s in sources:
            s["final_score"] = round(
                0.6 * s.get("vector_score", 0) + 0.4 * s.get("lexical_score", 0), 4
            )
        sources.sort(key=lambda x: x["final_score"], reverse=True)

    sources = sources[: cfg["top_k"]]
    context = "\n---\n".join(s["text"] for s in sources)
    return {
        "context": context,
        "sources": sources,
        "trace": trace,
        "config": cfg,
    }


def _retrieve_once(query: str, kb_id: str, cfg: dict) -> list[dict]:
    from src.storage.faiss_store import get_vector_store

    embedding = _embed_query(query)
    vector_results: list[dict] = []
    if embedding is not None:
        store = get_vector_store(kb_id, dim=len(embedding))
        vector_results = store.search(
            embedding,
            top_k=cfg["top_k"],
            threshold=cfg["similarity_threshold"],
        )
        for r in vector_results:
            r["vector_score"] = r.get("score", 0)
            r["lexical_score"] = 0.0

    lexical = _bm25_search(query, kb_id, cfg["bm25_top_k"])
    for r in lexical:
        r["lexical_score"] = r.get("score", 0)
        r["vector_score"] = 0.0

    merged = _merge_results(vector_results, lexical)
    for r in merged:
        r["final_score"] = round(max(r.get("vector_score", 0), r.get("lexical_score", 0)), 4)
    merged.sort(key=lambda x: x["final_score"], reverse=True)
    return merged[: cfg["top_k"]]


def _check_access(state: WorkflowState, kb_id: str) -> bool:
    from src.storage.models import get_db_session, KnowledgeBaseModel, UserModel

    session = next(get_db_session())
    try:
        kb = session.query(KnowledgeBaseModel).filter_by(id=kb_id).first()
        if not kb:
            return False
        scope = kb.access_scope or {"type": "all", "values": []}
        kind = scope.get("type", "all")
        if kind == "all":
            return True
        values = scope.get("values", []) or []
        user_id = state.get("user_id", "")
        if kind == "user_ids":
            return user_id in values
        if kind == "roles":
            role = state.get("_user_role", "")
            if not role:
                user = session.query(UserModel).filter_by(id=user_id).first()
                role = user.role if user else "member"
            return role in values or user_id in values
        return True
    finally:
        session.close()


def _embed_query(text: str) -> list[float] | None:
    try:
        base_url = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
        api_key = os.getenv("LLM_API_KEY", "")
        model = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")
        if not api_key:
            return None
        from openai import OpenAI
        client = OpenAI(base_url=base_url, api_key=api_key)
        response = client.embeddings.create(model=model, input=text)
        return response.data[0].embedding
    except Exception:
        return None


def _bm25_search(query: str, kb_id: str, top_k: int) -> list[dict]:
    from src.storage.faiss_store import get_vector_store

    store = get_vector_store(kb_id)
    query_terms = set(query.lower().split())
    results = []
    for i, text in enumerate(store._texts):
        text_terms = set(text.lower().split())
        overlap = len(query_terms & text_terms)
        if overlap > 0:
            results.append({
                "doc_id": store._doc_ids[i],
                "text": text,
                "score": float(overlap) / max(len(query_terms), 1),
            })
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]


def _merge_results(vector_results: list[dict], bm25_results: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for r in vector_results + bm25_results:
        key = r.get("doc_id", "") + "_" + r.get("text", "")[:50]
        if key not in seen:
            seen[key] = dict(r)
        else:
            for field in ("vector_score", "lexical_score", "score"):
                if r.get(field, 0) > seen[key].get(field, 0):
                    seen[key][field] = r[field]
    return list(seen.values())


def _rewrite_query(original: str, sources: list[dict]) -> str:
    terms = []
    for s in sources[:2]:
        terms.extend(s.get("text", "").split()[:20])
    extra = " ".join(dict.fromkeys(terms))[:200]
    return f"{original} {extra}".strip()
