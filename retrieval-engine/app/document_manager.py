
from app.db import (
    initialize_database,
    list_documents,
    get_document_detail,
    delete_document_records,
    get_document_statistics,
)

from app.qdrant_store import get_qdrant_store


def get_documents(limit=50, offset=0):
    initialize_database()

    return list_documents(
        limit=limit,
        offset=offset
    )


def get_document(document_id):
    initialize_database()

    document = get_document_detail(document_id)

    if not document:
        raise ValueError(
            f"Không tìm thấy tài liệu ID={document_id}"
        )

    return document


def get_statistics():
    initialize_database()

    stats = get_document_statistics()

    # Kiểm tra số vector đang lưu trong Qdrant
    store = get_qdrant_store()
    stats["total_vectors"] = store.count()

    return stats


def delete_document(document_id):
    """
    Xóa tài liệu theo thứ tự:

    1. Kiểm tra tài liệu tồn tại.
    2. Xóa vector Qdrant.
    3. Xóa chunks và FTS5 trong SQLite.
    4. Xóa document trong SQLite.

    Nếu Qdrant lỗi, không xóa dữ liệu SQLite.
    """

    initialize_database()

    document = get_document_detail(document_id)

    if not document:
        raise ValueError(
            f"Không tìm thấy tài liệu ID={document_id}"
        )

    store = get_qdrant_store()

    # Xóa vector trước
    store.delete_document_vectors(document_id)

    # Sau đó xóa dữ liệu SQLite
    deleted = delete_document_records(document_id)

    if not deleted:
        raise RuntimeError(
            "Đã xử lý Qdrant nhưng không xóa được "
            "document trong SQLite."
        )

    return {
        "document_id": document_id,
        "filename": document["filename"],
        "status": "deleted",
        "message": "Đã xóa tài liệu khỏi SQLite và Qdrant."
    }
