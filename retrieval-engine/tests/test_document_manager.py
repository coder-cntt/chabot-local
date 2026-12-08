
from app.document_manager import (
    get_documents,
    get_document,
    get_statistics,
    delete_document,
)


def main():
    print("\n========== DOCUMENT MANAGEMENT TEST ==========")

    # 1. Thống kê kho tài liệu
    print("\n--- 1. DOCUMENT STATISTICS ---")

    stats = get_statistics()

    for key, value in stats.items():
        print(f"{key}: {value}")

    # 2. Danh sách tài liệu
    print("\n--- 2. DOCUMENT LIST ---")

    documents = get_documents(limit=50, offset=0)

    if not documents:
        print("Chưa có tài liệu nào.")
    else:
        for document in documents:
            print(
                f"ID: {document['id']} | "
                f"File: {document['filename']} | "
                f"Chunks: {document['chunk_count']} | "
                f"Status: {document['index_status']}"
            )

    # 3. Xem chi tiết tài liệu
    if documents:
        document_id = documents[0]["id"]

        print("\n--- 3. DOCUMENT DETAIL ---")

        detail = get_document(document_id)

        for key, value in detail.items():
            print(f"{key}: {value}")

    # 4. Xóa tài liệu - yêu cầu xác nhận
    print("\n--- 4. DELETE DOCUMENT ---")

    delete_id = input(
        "Nhập ID tài liệu muốn xóa "
        "(Enter để bỏ qua): "
    ).strip()

    if delete_id:
        if not delete_id.isdigit():
            print("ID không hợp lệ.")
            return

        document_id = int(delete_id)

        confirmation = input(
            f"Bạn chắc chắn muốn xóa tài liệu "
            f"ID={document_id}? Nhập DELETE để xác nhận: "
        )

        if confirmation == "DELETE":
            result = delete_document(document_id)

            print("\nKết quả:")
            print(result)
        else:
            print("Đã hủy thao tác xóa.")

    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    main()
