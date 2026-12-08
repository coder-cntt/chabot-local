
import re

from app.db import get_connection


def build_fts_query(query: str):
    """
    Tách các từ trong câu hỏi thành truy vấn FTS5.
    Dùng OR để tránh bỏ sót kết quả khi chỉ một số từ xuất hiện.
    """

    tokens = re.findall(r"\w+", query, flags=re.UNICODE)

    tokens = [
        token for token in tokens
        if len(token) > 1
    ]

    tokens = list(dict.fromkeys(tokens))

    if not tokens:
        return None

    safe_tokens = [
        '"' + token.replace('"', '""') + '"'
        for token in tokens
    ]

    return " OR ".join(safe_tokens)


def search_keywords(query: str, limit=10):
    fts_query = build_fts_query(query)

    if not fts_query:
        return []

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                CAST(f.chunk_id AS INTEGER) AS chunk_id,
                bm25(chunks_fts) AS rank
            FROM chunks_fts f
            WHERE chunks_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (fts_query, limit),
        ).fetchall()

        return [
            {
                "chunk_id": int(row["chunk_id"]),
                "score": float(row["rank"]),
            }
            for row in rows
        ]

    finally:
        conn.close()
