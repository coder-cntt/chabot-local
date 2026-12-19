
import re

from app.config import (
    VECTOR_TOP_K,
    KEYWORD_TOP_K,
    FINAL_TOP_K,
    RRF_K,
)

from app.db import get_connection, get_chunks_by_ids
from app.qdrant_store import get_qdrant_store


def tokenize_query(query):
    """
    Tách câu hỏi thành các từ để truy vấn FTS5.
    Giữ nguyên ký tự Unicode, bao gồm tiếng Việt.
    """

    if not query or not query.strip():
        return []

    return re.findall(r"[\w]+", query.lower(), flags=re.UNICODE)


def search_keyword(query, limit=KEYWORD_TOP_K):
    """
    Tìm kiếm từ khóa bằng SQLite FTS5.
    Trả về danh sách chunk_id và thứ hạng.
    """

    tokens = tokenize_query(query)

    if not tokens:
        return []

    # Tạo biểu thức OR an toàn cho FTS5
    fts_query = " OR ".join(
        '"' + token.replace('"', '""') + '"'
        for token in tokens
    )

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                CAST(f.chunk_id AS INTEGER) AS chunk_id,
                bm25(chunks_fts) AS rank_score
            FROM chunks_fts f
            JOIN chunks c
                ON c.id = CAST(f.chunk_id AS INTEGER)
            JOIN documents d
                ON d.id = c.document_id
            WHERE chunks_fts MATCH ?
              AND d.index_status = 'indexed'
            ORDER BY rank_score ASC
            LIMIT ?
        """, (fts_query, limit)).fetchall()

        return [
            {
                "chunk_id": int(row["chunk_id"]),
                "rank_score": float(row["rank_score"]),
                "rank": index,
            }
            for index, row in enumerate(rows, start=1)
        ]

    finally:
        conn.close()



def reciprocal_rank_fusion(
    vector_results,
    keyword_results,
    top_k=FINAL_TOP_K,
    rrf_k=RRF_K,
):
    """
    Kết hợp Semantic Search và Keyword Search bằng RRF.

    Bảo toàn cosine score để phục vụ đánh giá relevance.
    Cosine score không tham gia trực tiếp vào công thức RRF.
    """

    scores = {}

    for rank, item in enumerate(vector_results, start=1):
        chunk_id = int(item["chunk_id"])

        scores.setdefault(chunk_id, {
            "chunk_id": chunk_id,
            "vector_rank": None,
            "keyword_rank": None,
            "cosine_score": None,
            "keyword_rank_score": None,
            "retrieval_score": 0.0,
        })

        scores[chunk_id]["vector_rank"] = rank
        scores[chunk_id]["cosine_score"] = float(
            item["score"]
        )

        scores[chunk_id]["retrieval_score"] += (
            1.0 / (rrf_k + rank)
        )

    for rank, item in enumerate(keyword_results, start=1):
        chunk_id = int(item["chunk_id"])

        scores.setdefault(chunk_id, {
            "chunk_id": chunk_id,
            "vector_rank": None,
            "keyword_rank": None,
            "cosine_score": None,
            "keyword_rank_score": None,
            "retrieval_score": 0.0,
        })

        scores[chunk_id]["keyword_rank"] = rank
        scores[chunk_id]["keyword_rank_score"] = float(
            item["rank_score"]
        )

        scores[chunk_id]["retrieval_score"] += (
            1.0 / (rrf_k + rank)
        )

    ranked = sorted(
        scores.values(),
        key=lambda item: item["retrieval_score"],
        reverse=True,
    )

    return ranked[:top_k]


def hybrid_search(
    query,
    top_k=FINAL_TOP_K,
    vector_top_k=VECTOR_TOP_K,
    keyword_top_k=KEYWORD_TOP_K,
):
    """
    Hybrid Search:
    Qdrant Semantic Search + SQLite FTS5 + RRF.
    """

    if not query or not query.strip():
        raise ValueError("Câu truy vấn không được để trống.")

    if top_k <= 0:
        raise ValueError("top_k phải lớn hơn 0.")

    # 1. Semantic Search
    vector_results = get_qdrant_store().search(
        query=query,
        limit=vector_top_k,
    )

    # 2. Keyword Search
    keyword_results = search_keyword(
        query=query,
        limit=keyword_top_k,
    )

    # 3. RRF
    fused_results = reciprocal_rank_fusion(
        vector_results=vector_results,
        keyword_results=keyword_results,
        top_k=top_k,
    )

    # 4. Lấy nội dung đầy đủ từ SQLite
    chunk_ids = [
        item["chunk_id"]
        for item in fused_results
    ]

    chunks = get_chunks_by_ids(chunk_ids)

    chunk_map = {
        int(chunk["id"]): chunk
        for chunk in chunks
    }

    results = []

    for item in fused_results:
        chunk = chunk_map.get(item["chunk_id"])

        # Bỏ qua kết quả không còn trong SQLite
        if not chunk:
            continue


        results.append({
            **chunk,
            "chunk_id": int(chunk["id"]),

            # Thứ hạng tìm kiếm
            "vector_rank": item["vector_rank"],
            "keyword_rank": item["keyword_rank"],

            # Điểm đánh giá riêng từng phương pháp
            "cosine_score": item["cosine_score"],
            "keyword_rank_score": item["keyword_rank_score"],

            # Điểm kết hợp RRF
            "retrieval_score": item["retrieval_score"],

            # Thông tin chẩn đoán
            "retrieval_methods": [
                method
                for method, rank in (
                    ("vector", item["vector_rank"]),
                    ("keyword", item["keyword_rank"]),
                )
                if rank is not None
            ],
        })

    return results
