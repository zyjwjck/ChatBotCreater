"""Tests for vector index consistency on reindex/delete."""
import uuid

import numpy as np


def test_remove_doc_preserves_other_vectors():
    from src.storage.faiss_store import VectorStore
    kb_id = f"faiss_{uuid.uuid4().hex[:8]}"
    store = VectorStore(kb_id, dim=4)
    store.add("doc1", ["text a"], np.array([[1, 0, 0, 0]], dtype="float32"))
    store.add("doc2", ["text b"], np.array([[0, 1, 0, 0]], dtype="float32"))

    store.remove_doc("doc1")
    results = store.search(np.array([[1, 0, 0, 0]], dtype="float32"), top_k=5, threshold=0.0)
    assert all(r["doc_id"] == "doc2" for r in results)
    assert any(r["text"] == "text b" for r in results)


def test_remove_last_document_gives_empty_index():
    from src.storage.faiss_store import VectorStore
    kb_id = f"faiss_{uuid.uuid4().hex[:8]}"
    store = VectorStore(kb_id, dim=4)
    store.add("doc1", ["only text"], np.array([[1, 0, 0, 0]], dtype="float32"))
    store.remove_doc("doc1")
    assert store.search(np.array([[1, 0, 0, 0]], dtype="float32"), top_k=5) == []


def test_embeddings_normalized():
    from src.storage.faiss_store import VectorStore
    kb_id = f"faiss_{uuid.uuid4().hex[:8]}"
    store = VectorStore(kb_id, dim=4)
    store.add("doc1", ["text"], np.array([[3, 4, 0, 0]], dtype="float32"))
    assert abs(np.linalg.norm(store._embeddings[0]) - 1.0) < 1e-5
