"""FAISS vector store wrapper with process-level write lock."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from src.config.settings import FAISS_DIR

_write_lock = threading.Lock()


class VectorStore:
    """Per-knowledge-base FAISS index with write serialization."""

    def __init__(self, kb_id: str, dim: int = 1024):
        self.kb_id = kb_id
        self.dim = dim
        self.index_path = FAISS_DIR / f"{kb_id}.index"
        self._index: faiss.IndexFlatIP | None = None
        self._doc_ids: list[str] = []  # parallel list: doc_id per vector
        self._texts: list[str] = []    # parallel list: chunk text per vector
        self._load()

    def _load(self):
        if self.index_path.exists():
            self._index = faiss.read_index(str(self.index_path))
            import json
            meta_path = FAISS_DIR / f"{self.kb_id}.meta.json"
            if meta_path.exists():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                self._doc_ids = meta.get("doc_ids", [])
                self._texts = meta.get("texts", [])
        else:
            self._index = faiss.IndexFlatIP(self.dim)

    def _save(self):
        faiss.write_index(self._index, str(self.index_path))
        import json
        meta_path = FAISS_DIR / f"{self.kb_id}.meta.json"
        meta_path.write_text(
            json.dumps({"doc_ids": self._doc_ids, "texts": self._texts}, ensure_ascii=False),
            encoding="utf-8",
        )

    def add(self, doc_id: str, texts: list[str], embeddings: np.ndarray):
        """Add documents. embeddings shape: (n, dim), normalized."""
        with _write_lock:
            ids = [doc_id] * len(texts)
            self._index.add(embeddings.astype("float32"))
            self._doc_ids.extend(ids)
            self._texts.extend(texts)
            self._save()

    def remove_doc(self, doc_id: str):
        """Remove all vectors belonging to a document. Rebuilds the index."""
        with _write_lock:
            new_doc_ids = []
            new_texts = []
            for did, txt in zip(self._doc_ids, self._texts):
                if did != doc_id:
                    new_doc_ids.append(did)
                    new_texts.append(txt)
            self._doc_ids = new_doc_ids
            self._texts = new_texts
            # Rebuild FAISS index from scratch (empty if no docs left)
            self._index = faiss.IndexFlatIP(self.dim)
            self._save()

    def search(self, query_embedding: np.ndarray, top_k: int = 5, threshold: float = 0.6) -> list[dict]:
        """Search top-k results. Returns list of {doc_id, text, score}."""
        if self._index is None or self._index.ntotal == 0:
            return []
        query = query_embedding.astype("float32").reshape(1, -1)
        k = min(top_k, self._index.ntotal)
        scores, indices = self._index.search(query, k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or score < threshold:
                continue
            results.append({
                "doc_id": self._doc_ids[idx],
                "text": self._texts[idx],
                "score": float(score),
            })
        return results


# Global registry of VectorStore instances
_stores: dict[str, VectorStore] = {}


def get_vector_store(kb_id: str, dim: int = 1024) -> VectorStore:
    if kb_id not in _stores:
        _stores[kb_id] = VectorStore(kb_id, dim)
    return _stores[kb_id]