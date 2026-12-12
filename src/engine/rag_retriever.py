"""RAG retrieval: presets, hybrid search, access scope, agent-rag and rerank."""
from __future__ import annotations

import os
import time
from typing import Any

import numpy as np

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
        sources = _rerank(query, sources, state, trace, kb_id=kb_id)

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

    embedding = _embed_query(query, kb_id=kb_id)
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
    max_rrf = max((r.get("rrf_score", 0) for r in merged), default=0) or 1
    for r in merged:
        r["final_score"] = round(r.get("rrf_score", 0) / max_rrf, 4)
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


def _embed_query(text: str, kb_id: str | None = None) -> np.ndarray | None:
    try:
        from src.rag.embedding import get_embedding_config
        cfg = get_embedding_config(kb_id=kb_id)
        if not cfg["api_key"]:
            return None
        from openai import OpenAI
        client = OpenAI(base_url=cfg["base_url"], api_key=cfg["api_key"])
        response = client.embeddings.create(model=cfg["model"], input=text)
        import numpy as np
        vec = np.asarray(response.data[0].embedding, dtype="float32")
        norm = np.linalg.norm(vec)
        return vec / norm if norm else vec
    except Exception:
        return None


def _bm25_search(query: str, kb_id: str, top_k: int) -> list[dict]:
    from src.rag.bm25_index import get_bm25_index
    return get_bm25_index(kb_id).search(query, top_k=top_k)


def _rerank(query: str, sources: list[dict], state: WorkflowState, trace: list[dict],
            kb_id: str | None = None) -> list[dict]:
    """Rerank with a configured rerank model; fall back to weighted fusion."""
    if not sources:
        return sources
    from src.storage.models import LLMModel, KnowledgeBaseModel, get_db_session

    workspace_id = state.get("_workspace_id", "")
    if not workspace_id and kb_id:
        session = next(get_db_session())
        try:
            kb = session.query(KnowledgeBaseModel).filter_by(id=kb_id).first()
            workspace_id = kb.workspace_id if kb else ""
        finally:
            session.close()

    session = next(get_db_session())
    try:
        model = session.query(LLMModel).filter_by(
            workspace_id=workspace_id, model_type="rerank", enabled=True
        ).first()
    finally:
        session.close()

    if model:
        try:
            from openai import OpenAI
            client = OpenAI(base_url=model.base_url, api_key=model.api_key_encrypted)
            response = client.chat.completions.create(
                model=model.model_name,
                messages=[{
                    "role": "user",
                    "content": (
                        "Score relevance of each passage to the query. "
                        "Return JSON array of floats in the same order.\n"
                        f"Query: {query}\n"
                        + "\n".join(f"[{i}] {s['text'][:300]}" for i, s in enumerate(sources))
                    ),
                }],
                temperature=0,
            )
            import json
            scores = json.loads(response.choices[0].message.content.strip())
            if isinstance(scores, list) and len(scores) == len(sources):
                for s, score in zip(sources, scores):
                    s["rerank_score"] = float(score)
                    s["final_score"] = float(score)
                sources.sort(key=lambda x: x["final_score"], reverse=True)
                trace.append({"rerank": "model", "model": model.name})
                return sources
        except Exception as exc:
            trace.append({"rerank": "model_failed", "error": str(exc)[:200]})

    for s in sources:
        s["final_score"] = round(
            0.6 * s.get("vector_score", 0) + 0.4 * s.get("lexical_score", 0), 4
        )
    sources.sort(key=lambda x: x["final_score"], reverse=True)
    trace.append({"rerank": "weighted_fallback"})
    return sources


def _merge_results(vector_results: list[dict], bm25_results: list[dict]) -> list[dict]:
    """Reciprocal rank fusion of the two retrieval channels."""
    rrf_k = 60
    scores: dict[str, float] = {}
    docs: dict[str, dict] = {}
    for channel_results in (vector_results, bm25_results):
        for rank, r in enumerate(channel_results, 1):
            key = r.get("doc_id", "") + "_" + r.get("text", "")[:50]
            scores[key] = scores.get(key, 0) + 1.0 / (rrf_k + rank)
            if key not in docs:
                docs[key] = dict(r)
    merged = []
    for key, doc in docs.items():
        doc["rrf_score"] = round(scores[key], 6)
        merged.append(doc)
    return merged


def _rewrite_query(original: str, sources: list[dict]) -> str:
    terms = []
    for s in sources[:2]:
        terms.extend(s.get("text", "").split()[:20])
    extra = " ".join(dict.fromkeys(terms))[:200]
    return f"{original} {extra}".strip()
