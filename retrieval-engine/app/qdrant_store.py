
from functools import lru_cache

from qdrant_client import QdrantClient, models

from app.config import (
    QDRANT_PATH,
    QDRANT_COLLECTION,
    EMBEDDING_DIMENSION,
)
from app.embedding import embed_passages, embed_query


class QdrantVectorStore:

    def __init__(self):
        QDRANT_PATH.mkdir(parents=True, exist_ok=True)

        # Qdrant Local - Embedded mode
        self.client = QdrantClient(
            path=str(QDRANT_PATH)
        )

        self._ensure_collection()

    def _ensure_collection(self):
        if not self.client.collection_exists(
            collection_name=QDRANT_COLLECTION
        ):
            self.client.create_collection(
                collection_name=QDRANT_COLLECTION,
                vectors_config=models.VectorParams(
                    size=EMBEDDING_DIMENSION,
                    distance=models.Distance.COSINE,
                ),
            )

    def recreate_collection(self):
        """
        Xóa và tạo lại collection.
        Không xóa dữ liệu SQLite.
        """

        if self.client.collection_exists(
            collection_name=QDRANT_COLLECTION
        ):
            self.client.delete_collection(
                collection_name=QDRANT_COLLECTION
            )

        self._ensure_collection()

    def upsert_chunks(self, chunks, batch_size=16):
        """
        Tạo embedding và lưu các chunk vào Qdrant.
        ID của Qdrant point chính là ID chunk trong SQLite.
        """

        if not chunks:
            return 0

        total_inserted = 0

        for start in range(0, len(chunks), batch_size):
            batch = chunks[start:start + batch_size]

            texts = [
                item["content"]
                for item in batch
            ]

            vectors = embed_passages(texts)

            points = []

            for item, vector in zip(batch, vectors):
                payload = {
                    "chunk_id": int(item["id"]),
                    "document_id": int(item["document_id"]),
                    "filename": item.get("filename"),
                    "chunk_index": int(item["chunk_index"]),
                    "page_number": item.get("page_number"),
                    "section_title": item.get("section_title"),
                }

                points.append(
                    models.PointStruct(
                        id=int(item["id"]),
                        vector=vector,
                        payload=payload,
                    )
                )

            self.client.upsert(
                collection_name=QDRANT_COLLECTION,
                points=points,
                wait=True,
            )

            total_inserted += len(points)

            print(
                f"Qdrant: {total_inserted}/{len(chunks)} points"
            )

        return total_inserted

    def search(self, query, limit=10):
        """
        Tìm kiếm vector theo câu hỏi.
        """

        vector = embed_query(query)

        response = self.client.query_points(
            collection_name=QDRANT_COLLECTION,
            query=vector,
            limit=limit,
            with_payload=True,
        )

        results = []

        for point in response.points:
            results.append({
                "chunk_id": int(point.id),
                "score": float(point.score),
                "payload": point.payload or {},
            })

        return results

    def count(self):
        result = self.client.count(
            collection_name=QDRANT_COLLECTION,
            exact=True,
        )

        return result.count
    
    def delete_document_vectors(self, document_id):
        """
        Xóa tất cả vector thuộc một document_id.
        """

        from qdrant_client import models

        result = self.client.delete(
            collection_name=QDRANT_COLLECTION,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(
                                value=int(document_id)
                            )
                        )
                    ]
                )
            ),
            wait=True
        )

        return result

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


# Singleton: tái sử dụng Qdrant client trong cùng một tiến trình.

@lru_cache(maxsize=1)
def get_qdrant_store():
    return QdrantVectorStore()


def close_qdrant_store():
    if get_qdrant_store.cache_info().currsize == 0:
        return

    store = get_qdrant_store()
    store.close()
    get_qdrant_store.cache_clear()
