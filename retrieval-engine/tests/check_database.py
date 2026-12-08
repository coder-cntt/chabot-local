
from app.db import get_connection


def main():
    conn = get_connection()

    try:
        documents = conn.execute(
            "SELECT COUNT(*) FROM documents"
        ).fetchone()[0]

        chunks = conn.execute(
            "SELECT COUNT(*) FROM chunks"
        ).fetchone()[0]

        fts_chunks = conn.execute(
            "SELECT COUNT(*) FROM chunks_fts"
        ).fetchone()[0]

        print("===== SQLITE DATABASE STATUS =====")
        print("Documents:", documents)
        print("Chunks:", chunks)
        print("FTS5 records:", fts_chunks)

        rows = conn.execute("""
            SELECT
                d.filename,
                COUNT(c.id) AS chunk_count
            FROM documents d
            LEFT JOIN chunks c
                ON c.document_id = d.id
            GROUP BY d.id
            ORDER BY d.id
        """).fetchall()

        print("\n===== DOCUMENT DETAILS =====")

        for row in rows:
            print(
                f"{row['filename']} | "
                f"{row['chunk_count']} chunks"
            )

    finally:
        conn.close()


if __name__ == "__main__":
    main()
