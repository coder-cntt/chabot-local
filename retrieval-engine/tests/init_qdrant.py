
from app.config import QDRANT_COLLECTION
from app.db import initialize_database
from app.qdrant_store import QdrantVectorStore


def main():
    initialize_database()

    with QdrantVectorStore() as store:
        print("Qdrant Local đã khởi tạo.")
        print("Collection:", QDRANT_COLLECTION)
        print("Số vector hiện tại:", store.count())


if __name__ == "__main__":
    main()
