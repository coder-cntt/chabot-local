
from pathlib import Path

from app.db import (
    list_documents_for_table_backfill,
    update_document_table_extraction_status,
)

from app.table_extraction.table_extractor import (
    extract_tables_from_pdf,
)

from app.table_extraction.table_storage import (
    save_extracted_tables,
)


def backfill_document_tables(batch_size=10):
    """
    Trích xuất bảng cho các PDF đã indexed nhưng chưa xử lý bảng.

    Không chạy embedding và không cập nhật Qdrant.
    """

    if batch_size <= 0:
        raise ValueError("batch_size phải lớn hơn 0.")

    summary = {
        "processed": 0,
        "completed": 0,
        "with_tables": 0,
        "without_tables": 0,
        "failed": 0,
        "details": [],
    }

    while True:
        documents = list_documents_for_table_backfill(
            limit=batch_size,
            offset=0,
        )

        if not documents:
            break

        for document in documents:
            document_id = document["id"]
            filename = document["filename"]

            summary["processed"] += 1

            print(
                f"\n[{summary['processed']}] "
                f"Đang xử lý: {filename}"
            )

            try:
                file_path = Path(document["file_path"])
                if not file_path.exists():
                    raise FileNotFoundError(
                        f"Không tìm thấy PDF: {file_path}"
                    )

                update_document_table_extraction_status(
                    document_id,
                    "pending",
                )

                tables = extract_tables_from_pdf(
                    str(file_path)
                )

                table_count = save_extracted_tables(
                    document_id,
                    tables,
                )

                summary["completed"] += 1

                if table_count:
                    summary["with_tables"] += 1
                    message = f"Đã trích xuất {table_count} bảng."
                else:
                    summary["without_tables"] += 1
                    message = "Đã xử lý, không tìm thấy bảng."

                summary["details"].append({
                    "document_id": document_id,
                    "filename": filename,
                    "status": "completed",
                    "table_count": table_count,
                    "message": message,
                })

                print(message)

            except Exception as error:
                summary["failed"] += 1

                error_message = str(error)

                try:
                    update_document_table_extraction_status(
                        document_id,
                        "failed",
                        error_message=error_message,
                    )
                except Exception as status_error:
                    error_message += (
                        f"; Không cập nhật được trạng thái: "
                        f"{status_error}"
                    )

                summary["details"].append({
                    "document_id": document_id,
                    "filename": filename,
                    "status": "failed",
                    "table_count": 0,
                    "message": error_message,
                })

                print(f"LỖI: {error_message}")

    print("\n========== BACKFILL SUMMARY ==========")
    print(f"Đã xử lý: {summary['processed']}")
    print(f"Hoàn thành: {summary['completed']}")
    print(f"Có bảng: {summary['with_tables']}")
    print(f"Không có bảng: {summary['without_tables']}")
    print(f"Thất bại: {summary['failed']}")

    return summary
