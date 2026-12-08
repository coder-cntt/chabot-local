
from app.db import (
    initialize_database,
    rebuild_fts_index,
    get_all_chunks,
)

from app.qdrant_store import QdrantVectorStore


def main():
    print("=== REBUILD QDRANT INDEX ===")

    # 1. Kiểm tra cấu trúc SQLite
    initialize_database()

    # 2. Đồng bộ lại FTS5
    print("\n[1/4] Rebuilding SQLite FTS5...")
    rebuild_fts_index()

    # 3. Lấy tất cả chunk
    print("\n[2/4] Loading chunks from SQLite...")
    chunks = get_all_chunks()

    print("Total chunks:", len(chunks))

    if not chunks:
        print(
            "Chưa có chunk trong SQLite. "
            "Hãy nhập tài liệu và tạo chunk trước."
        )
        return

    # 4. Tạo lại collection và index
    print("\n[3/4] Rebuilding Qdrant collection...")

    with QdrantVectorStore() as store:
        store.recreate_collection()

        inserted = store.upsert_chunks(
            chunks,
            batch_size=16,
        )

        print("\n[4/4] Verification")
        print("Expected vectors:", len(chunks))
        print("Inserted vectors:", inserted)
        print("Qdrant vector count:", store.count())

    print("\nREBUILD COMPLETED")


if __name__ == "__main__":
    main()
