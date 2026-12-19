import app.rag_service as rag_service
from app.rag_service import evaluate_relevance


def make_source(
    cosine_score,
    vector_rank=1,
    keyword_rank=None,
    retrieval_methods=None,
):
    return {
        "cosine_score": cosine_score,
        "retrieval_methods": retrieval_methods or ["vector"],
        "vector_rank": vector_rank,
        "keyword_rank": keyword_rank,
        "content": "Nội dung tài liệu kiểm thử.",
    }


def test_empty_sources_are_not_relevant():
    result = evaluate_relevance([])

    assert result["is_relevant"] is False
    assert result["reason"] == "no_sources"


def test_strong_semantic_match_is_relevant():
    sources = [
        make_source(0.89),
        make_source(0.87, vector_rank=2),
    ]

    result = evaluate_relevance(sources)

    assert result["is_relevant"] is True
    assert result["reason"] == "semantic_match"
    assert result["max_cosine_score"] == 0.89


def test_weak_semantic_matches_are_not_relevant():
    sources = [
        make_source(0.79),
        make_source(0.78, vector_rank=2),
    ]

    result = evaluate_relevance(sources)

    assert result["is_relevant"] is False
    assert result["reason"] == "weak_semantic_match"


def test_keyword_only_match_is_not_relevant():
    sources = [
        make_source(
            0.95,
            vector_rank=None,
            keyword_rank=1,
            retrieval_methods=["keyword"],
        )
    ]

    result = evaluate_relevance(sources)

    assert result["is_relevant"] is False
    assert result["reason"] == "no_vector_evidence"


def test_missing_cosine_score_is_not_relevant():
    sources = [
        make_source(None),
    ]

    result = evaluate_relevance(sources)

    assert result["is_relevant"] is False
    assert result["reason"] == "no_vector_evidence"


def test_threshold_boundary_is_inclusive():
    result = evaluate_relevance(
        [make_source(0.82)],
        min_cosine_score=0.82,
    )

    assert result["is_relevant"] is True


def test_relevance_result_contains_diagnostic_fields():
    result = evaluate_relevance([make_source(0.89)])

    assert "is_relevant" in result
    assert "reason" in result
    assert "max_cosine_score" in result
    assert "threshold" in result
    assert "vector_source_count" in result


def test_irrelevant_context_does_not_call_llm(monkeypatch):
    sources = [
        make_source(0.80),
        make_source(0.79, vector_rank=2),
    ]

    monkeypatch.setattr(
        rag_service,
        "retrieve",
        lambda **kwargs: {
            "sources": sources,
            "context": "Một đoạn tài liệu không liên quan.",
        },
    )

    llm_called = False

    def fake_chat_completion(**kwargs):
        nonlocal llm_called
        llm_called = True
        return "Câu trả lời giả lập."

    monkeypatch.setattr(
        rag_service,
        "chat_completion",
        fake_chat_completion,
    )

    result = rag_service.ask_rag("Câu hỏi không liên quan")

    assert result["status"] == "no_context"
    assert result["sources"] == []
    assert result["documents"] == []
    assert result["retrieval_count"] == 0
    assert llm_called is False