
from app.hybrid_search import reciprocal_rank_fusion


def test_rrf_preserves_cosine_score():
    vector_results = [
        {"chunk_id": 1, "score": 0.91},
        {"chunk_id": 2, "score": 0.72},
    ]

    keyword_results = []

    results = reciprocal_rank_fusion(
        vector_results,
        keyword_results,
        top_k=5,
    )

    assert results[0]["chunk_id"] == 1
    assert results[0]["cosine_score"] == 0.91
    assert results[1]["cosine_score"] == 0.72


def test_rrf_preserves_keyword_score():
    vector_results = []

    keyword_results = [
        {"chunk_id": 1, "rank_score": -2.5, "rank": 1},
    ]

    results = reciprocal_rank_fusion(
        vector_results,
        keyword_results,
        top_k=5,
    )

    assert results[0]["chunk_id"] == 1
    assert results[0]["cosine_score"] is None
    assert results[0]["keyword_rank_score"] == -2.5


def test_rrf_merges_vector_and_keyword_results():
    vector_results = [
        {"chunk_id": 1, "score": 0.91},
        {"chunk_id": 2, "score": 0.72},
    ]

    keyword_results = [
        {"chunk_id": 2, "rank_score": -2.5, "rank": 1},
        {"chunk_id": 3, "rank_score": -1.5, "rank": 2},
    ]

    results = reciprocal_rank_fusion(
        vector_results,
        keyword_results,
        top_k=5,
    )

    result_map = {
        item["chunk_id"]: item
        for item in results
    }

    assert result_map[2]["cosine_score"] == 0.72
    assert result_map[2]["vector_rank"] == 2
    assert result_map[2]["keyword_rank"] == 1

    assert result_map[3]["cosine_score"] is None
    assert result_map[3]["keyword_rank"] == 2


def test_rrf_score_is_unchanged():
    vector_results = [
        {"chunk_id": 1, "score": 0.91},
    ]

    keyword_results = [
        {"chunk_id": 1, "rank_score": -2.5, "rank": 1},
    ]

    results = reciprocal_rank_fusion(
        vector_results,
        keyword_results,
        top_k=5,
        rrf_k=60,
    )

    expected = (1 / 61) + (1 / 61)

    assert abs(
        results[0]["retrieval_score"] - expected
    ) < 1e-10
