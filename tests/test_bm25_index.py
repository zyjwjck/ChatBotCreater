"""Tests for the persistent BM25 index."""
import uuid


def test_tokenize_chinese_and_latin():
    from src.rag.bm25_index import tokenize
    tokens = tokenize("用户申请退款 refund流程")
    assert "退款" in tokens or "退款流程" in tokens
    assert "refund" in tokens


def test_add_search_persist_and_remove():
    from src.rag.bm25_index import BM25Index
    kb_id = f"test_{uuid.uuid4().hex[:8]}"
    index = BM25Index(kb_id)
    index.add("doc1", ["用户如何申请退款流程", "报销制度说明"])
    index.add("doc2", ["产品的价格是多少", "发货时间通常三天"])

    results = index.search("如何退款", top_k=5)
    assert results and results[0]["doc_id"] == "doc1"

    reloaded = BM25Index(kb_id)
    assert len(reloaded.search("退款", top_k=5)) >= 1

    reloaded.remove_doc("doc1")
    assert all(r["doc_id"] != "doc1" for r in reloaded.search("退款", top_k=5))
    assert reloaded.search("发货时间", top_k=5)


def test_empty_index_returns_no_results():
    from src.rag.bm25_index import BM25Index
    index = BM25Index(f"empty_{uuid.uuid4().hex[:8]}")
    assert index.search("任何问题") == []
