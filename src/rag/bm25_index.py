"""Persistent per-KB BM25 index with Chinese tokenization."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

from src.config.settings import FAISS_DIR

_INDEX_DIR = FAISS_DIR / "bm25"
_write_lock = threading.Lock()

try:
    import jieba
except ImportError:  # pragma: no cover
    jieba = None

try:
    from rank_bm25 import BM25Okapi
except ImportError:  # pragma: no cover
    BM25Okapi = None


def tokenize(text: str) -> list[str]:
    """Tokenize for BM25. Chinese uses jieba; latin words keep as-is."""
    if not text:
        return []
    tokens: list[str] = []
    for segment in re.findall(r"[\u4e00-\u9fff]+|[A-Za-z0-9_]+", text.lower()):
        if "\u4e00" <= segment[0] <= "\u9fff":
            if jieba:
                tokens.extend(t for t in jieba.lcut(segment) if t.strip())
            else:
                tokens.extend(segment[i:i + 2] for i in range(0, len(segment), 2))
        else:
            tokens.append(segment)
    return tokens


class BM25Index:
    """Persistent BM25 index for one knowledge base."""

    def __init__(self, kb_id: str):
        self.kb_id = kb_id
        self.path = _INDEX_DIR / f"{kb_id}.json"
        self._doc_ids: list[str] = []
        self._texts: list[str] = []
        self._tokens: list[list[str]] = []
        self._bm25 = None
        with _write_lock:
            self._load()

    def _load(self):
        _INDEX_DIR.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self._doc_ids = data.get("doc_ids", [])
                self._texts = data.get("texts", [])
                self._tokens = data.get("tokens", [])
                self._rebuild_bm25()
            except Exception:
                self._doc_ids, self._texts, self._tokens = [], [], []

    def _rebuild_bm25(self):
        if BM25Okapi and self._tokens:
            self._bm25 = BM25Okapi(self._tokens)
        else:
            self._bm25 = None

    def _save(self):
        self.path.write_text(json.dumps({
            "doc_ids": self._doc_ids,
            "texts": self._texts,
            "tokens": self._tokens,
        }, ensure_ascii=False), encoding="utf-8")

    def add(self, doc_id: str, texts: list[str]):
        with _write_lock:
            for text in texts:
                self._doc_ids.append(doc_id)
                self._texts.append(text)
                self._tokens.append(tokenize(text))
            self._rebuild_bm25()
            self._save()

    def remove_doc(self, doc_id: str):
        with _write_lock:
            keep = [i for i, did in enumerate(self._doc_ids) if did != doc_id]
            self._doc_ids = [self._doc_ids[i] for i in keep]
            self._texts = [self._texts[i] for i in keep]
            self._tokens = [self._tokens[i] for i in keep]
            self._rebuild_bm25()
            self._save()

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        if not self._tokens:
            return []
        query_tokens = tokenize(query)
        if not query_tokens:
            return []
        if self._bm25 is not None:
            scores = self._bm25.get_scores(query_tokens)
            if max(scores) <= 0:
                scores = self._overlap_scores(query_tokens)
        else:
            scores = self._overlap_scores(query_tokens)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        results = []
        for i in ranked[:top_k]:
            if scores[i] <= 0:
                continue
            results.append({
                "doc_id": self._doc_ids[i],
                "text": self._texts[i],
                "score": float(scores[i]),
            })
        return results

    def _overlap_scores(self, query_tokens: list[str]) -> list[float]:
        qset = set(query_tokens)
        scores = []
        for tokens in self._tokens:
            tset = set(tokens)
            overlap = len(qset & tset)
            scores.append(float(overlap) / max(len(qset), 1))
        return scores

    def rebuild_from_texts(self, doc_ids: list[str], texts: list[str]):
        with _write_lock:
            self._doc_ids = list(doc_ids)
            self._texts = list(texts)
            self._tokens = [tokenize(t) for t in texts]
            self._rebuild_bm25()
            self._save()


_indexes: dict[str, BM25Index] = {}


def get_bm25_index(kb_id: str) -> BM25Index:
    if kb_id not in _indexes:
        _indexes[kb_id] = BM25Index(kb_id)
    return _indexes[kb_id]
