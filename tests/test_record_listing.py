"""Without a language model the copilot lists keyword and meaning matches, not every nearest record."""
from rag.assistant import HealthcareAssistant
from rag.embedding_service import EmbeddingService


def item(record_id, bm25=None, vector=None, distance=None, rerank=None):
    return {"id": record_id, "type": "lab_report", "title": record_id, "text": record_id, "date": None,
            "bm25_rank": bm25, "vector_rank": vector, "vector_distance": distance, "rerank_score": rerank}


def search(candidates, rerank="DISABLED"):
    return {"results": candidates[:5], "candidates": candidates, "stages": {"rerank_status": rerank}}


def test_keeps_keyword_and_close_meaning_matches_and_drops_far_ones(monkeypatch):
    monkeypatch.setattr(EmbeddingService, "is_semantic", classmethod(lambda cls: True))
    found = HealthcareAssistant.listing(search([
        item("both", bm25=1, vector=1, distance=0.5),
        item("words", bm25=2),
        item("close", vector=2, distance=0.6),
        item("far", vector=3, distance=0.85),
    ]), facts=[item("topic")])
    assert [(r["id"], r["found_by"]) for r in found] == [
        ("both", "both"), ("words", "keywords"), ("close", "meaning"), ("topic", "topic")]


def test_a_high_rerank_score_keeps_a_far_match_and_orders_the_list(monkeypatch):
    monkeypatch.setattr(EmbeddingService, "is_semantic", classmethod(lambda cls: True))
    found = HealthcareAssistant.listing(search([
        item("words", bm25=1, rerank=-10.5),
        item("far but relevant", vector=1, distance=0.9, rerank=-2.0),
        item("far", vector=2, distance=0.9, rerank=-11.0),
    ], rerank="APPLIED"), facts=[])
    assert [r["id"] for r in found] == ["far but relevant", "words"]


def test_word_vectors_already_require_a_shared_word(monkeypatch):
    monkeypatch.setattr(EmbeddingService, "is_semantic", classmethod(lambda cls: False))
    found = HealthcareAssistant.listing(search([item("shared word", vector=1, distance=0.95)]), facts=[])
    assert [r["id"] for r in found] == ["shared word"]


def test_nothing_relevant_lists_nothing(monkeypatch):
    monkeypatch.setattr(EmbeddingService, "is_semantic", classmethod(lambda cls: True))
    assert HealthcareAssistant.listing(search([item("far", vector=1, distance=0.9)]), facts=[]) == []
