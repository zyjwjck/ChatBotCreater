"""Document import pipeline: multi-format parsing, preset chunking, indexing."""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

from src.rag.presets import resolve_rag_config
from src.storage.models import (
    get_db_session, KnowledgeBaseModel, RagDocumentModel, RagIndexJobModel,
)

SUPPORTED_FORMATS = {".txt", ".md", ".pdf", ".docx", ".html"}


def import_document(kb_id: str, file_path: str, preset: str = "standard",
                    doc_id: str | None = None, job_id: str | None = None) -> dict:
    """Import a document into a knowledge base using a RAG preset."""
    path = Path(file_path)
    if not path.exists():
        return _fail(doc_id, job_id, f"File not found: {file_path}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        return _fail(doc_id, job_id, f"Unsupported format: {ext}")

    _set_status(doc_id, job_id, "parsing", 10)
    try:
        text = _parse_document(file_path, ext)
    except Exception as e:
        return _fail(doc_id, job_id, f"Parse failed: {e}")
    if not text.strip():
        return _fail(doc_id, job_id, "Document is empty")

    cfg = resolve_rag_config({"rag_preset": preset})
    chunks = _chunk_text(text, cfg["chunk_size"], cfg["chunk_overlap"])
    if not chunks:
        return _fail(doc_id, job_id, "No chunks produced")

    _set_status(doc_id, job_id, "embedding", 45)
    embeddings = _embed_chunks(chunks)
    if embeddings is None:
        return _fail(doc_id, job_id, "Embedding failed (no API key?)")

    _set_status(doc_id, job_id, "indexing", 80)
    actual_doc_id = doc_id or uuid.uuid4().hex
    from src.storage.faiss_store import get_vector_store
    store = get_vector_store(kb_id, dim=len(embeddings[0]))
    store.add(actual_doc_id, chunks, embeddings)

    _set_status(doc_id, job_id, "completed", 100, chunk_count=len(chunks), preset=preset)
    return {
        "status": "ok",
        "doc_id": actual_doc_id,
        "chunks": len(chunks),
        "preset": preset,
        "chunk_size": cfg["chunk_size"],
    }


def reindex_document(kb_id: str, doc_id: str, preset: str) -> dict:
    session = next(get_db_session())
    try:
        doc = session.query(RagDocumentModel).filter_by(id=doc_id, kb_id=kb_id).first()
        if not doc:
            return {"status": "error", "error": "Document not found"}
        file_path = doc.file_path
        doc.status = "queued"
        session.commit()
    finally:
        session.close()

    from src.storage.faiss_store import get_vector_store
    try:
        get_vector_store(kb_id).remove_doc(doc_id)
    except Exception:
        pass
    return import_document(kb_id, file_path, preset=preset, doc_id=doc_id)


def list_documents(kb_id: str) -> list[dict]:
    session = next(get_db_session())
    try:
        rows = session.query(RagDocumentModel).filter_by(kb_id=kb_id).all()
        return [
            {
                "id": d.id, "name": d.name, "format": d.format, "size": d.size,
                "status": d.status, "chunk_count": d.chunk_count, "preset": d.preset,
                "error": d.error, "created_at": str(d.created_at),
            }
            for d in rows
        ]
    finally:
        session.close()


def list_jobs(kb_id: str) -> list[dict]:
    session = next(get_db_session())
    try:
        rows = session.query(RagIndexJobModel).filter_by(kb_id=kb_id).all()
        return [
            {
                "id": j.id, "doc_id": j.doc_id, "action": j.action, "status": j.status,
                "progress": j.progress, "preset": j.preset, "error": j.error,
                "created_at": str(j.created_at),
            }
            for j in rows
        ]
    finally:
        session.close()


def _set_status(doc_id: str | None, job_id: str | None, status: str,
                progress: int | None = None, chunk_count: int | None = None,
                preset: str | None = None):
    if not doc_id and not job_id:
        return
    session = next(get_db_session())
    try:
        if doc_id:
            doc = session.query(RagDocumentModel).filter_by(id=doc_id).first()
            if doc:
                doc.status = status
                if chunk_count is not None:
                    doc.chunk_count = chunk_count
                if preset:
                    doc.preset = preset
        if job_id:
            job = session.query(RagIndexJobModel).filter_by(id=job_id).first()
            if job:
                job.status = status
                if progress is not None:
                    job.progress = progress
                if preset:
                    job.preset = preset
        session.commit()
    finally:
        session.close()


def _fail(doc_id: str | None, job_id: str | None, error: str) -> dict:
    if doc_id or job_id:
        session = next(get_db_session())
        try:
            if doc_id:
                doc = session.query(RagDocumentModel).filter_by(id=doc_id).first()
                if doc:
                    doc.status = "failed"
                    doc.error = error
            if job_id:
                job = session.query(RagIndexJobModel).filter_by(id=job_id).first()
                if job:
                    job.status = "failed"
                    job.error = error
            session.commit()
        finally:
            session.close()
    return {"status": "error", "error": error}


def _parse_document(file_path: str, ext: str) -> str:
    if ext in (".txt", ".md"):
        return Path(file_path).read_text(encoding="utf-8", errors="ignore")
    if ext == ".pdf":
        from pypdf import PdfReader
        return "\n".join(page.extract_text() or "" for page in PdfReader(file_path).pages)
    if ext == ".docx":
        from docx import Document
        return "\n".join(p.text for p in Document(file_path).paragraphs)
    if ext == ".html":
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(Path(file_path).read_text(encoding="utf-8", errors="ignore"), "html.parser")
        return soup.get_text()
    return ""


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    chunks = []
    start = 0
    step = max(chunk_size - overlap, 1)
    while start < len(text):
        chunk = text[start:start + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
        start += step
    return chunks


def _embed_chunks(chunks: list[str]) -> list[list[float]] | None:
    try:
        base_url = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
        api_key = os.getenv("LLM_API_KEY", "")
        model = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")
        if not api_key:
            return None
        from openai import OpenAI
        client = OpenAI(base_url=base_url, api_key=api_key)
        embeddings = []
        for i in range(0, len(chunks), 20):
            resp = client.embeddings.create(model=model, input=chunks[i:i + 20])
            embeddings.extend(item.embedding for item in resp.data)
        return embeddings
    except Exception:
        return None
