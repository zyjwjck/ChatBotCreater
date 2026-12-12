"""Tests for model-based reranking with graceful degradation."""
from unittest.mock import MagicMock, patch

from src.engine.rag_retriever import _rerank


def _sources():
    return [
        {"text": "退款流程说明", "vector_score": 0.9, "lexical_score": 0.1, "final_score": 0.9},
        {"text": "产品价格表", "vector_score": 0.2, "lexical_score": 0.8, "final_score": 0.8},
    ]


def test_model_rerank_reorders():
    model = MagicMock(base_url="http://x", api_key_encrypted="k", model_name="rerank", name="r1")
    session = MagicMock()
    session.query.return_value.filter_by.return_value.first.return_value = model
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = "[0.1, 0.95]"
    client = MagicMock()
    client.chat.completions.create.return_value = response

    with patch("src.storage.models.get_db_session", return_value=iter([session])), \
         patch("openai.OpenAI", return_value=client):
        sources = _rerank("价格", _sources(), {"_workspace_id": "ws"}, [])

    assert sources[0]["text"] == "产品价格表"
    assert sources[0]["final_score"] == 0.95


def test_rerank_failure_falls_back_to_weighted():
    session = MagicMock()
    session.query.return_value.filter_by.return_value.first.return_value = None
    with patch("src.storage.models.get_db_session", return_value=iter([session])):
        sources = _rerank("价格", _sources(), {"_workspace_id": "ws"}, [])

    assert sources[0]["text"] == "退款流程说明"
    assert sources[0]["final_score"] == round(0.6 * 0.9 + 0.4 * 0.1, 4)
