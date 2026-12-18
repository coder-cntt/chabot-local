
import json

from app.db import get_connection


def save_extracted_tables(
    document_id: int,
    tables: list[dict],
) -> int:
    """
    Lưu danh sách bảng của một tài liệu.

    Thực hiện trong một transaction:
    - Xóa dữ liệu bảng cũ của tài liệu.
    - Ghi dữ liệu bảng mới.
    - Nếu có lỗi, SQLite rollback toàn bộ.
    """

    if document_id <= 0:
        raise ValueError("document_id không hợp lệ.")

    conn = get_connection()

    try:
        with conn:
            document = conn.execute(
                """
                SELECT id
                FROM documents
                WHERE id = ?
                """,
                (document_id,),
            ).fetchone()

            if document is None:
                raise ValueError(
                    f"Không tìm thấy document_id={document_id}."
                )

            
            conn.execute(
                """
                DELETE FROM extracted_tables
                WHERE document_id = ?
                """,
                (document_id,),
            )

            for table in tables:
                conn.execute(
                    """
                    INSERT INTO extracted_tables (
                        document_id,
                        page_number,
                        table_number,
                        bbox_json,
                        headers_json,
                        header_rows_json,
                        raw_rows_json,
                        rows_json,
                        header_row_count,
                        fill_merged_headers,
                        column_count,
                        row_count
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        document_id,
                        table["page_number"],
                        table["table_number"],
                        json.dumps(
                            table.get("bbox"),
                            ensure_ascii=False,
                        ),
                        json.dumps(
                            table["headers"],
                            ensure_ascii=False,
                        ),
                        json.dumps(
                            table["header_rows"],
                            ensure_ascii=False,
                        ),
                        json.dumps(
                            table["raw_rows"],
                            ensure_ascii=False,
                        ),
                        json.dumps(
                            table["rows"],
                            ensure_ascii=False,
                        ),
                        table["header_row_count"],
                        int(table["fill_merged_headers"]),
                        table["column_count"],
                        table["row_count"],
                    ),
                )

            # Cập nhật trạng thái sau khi xử lý toàn bộ bảng.
            # Kể cả khi tables = [], tài liệu vẫn completed.
            conn.execute(
                """
                UPDATE documents
                SET table_extraction_status = 'completed',
                    table_extraction_error = NULL,
                    tables_extracted_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (document_id,),
            )

            # Cập nhật trạng thái kể cả khi không tìm thấy bảng.
            conn.execute(
                """
                UPDATE documents
                SET table_extraction_status = 'completed',
                    table_extraction_error = NULL,
                    tables_extracted_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (document_id,),
            )

        return len(tables)

    finally:
        conn.close()


def get_tables_for_document(
    document_id: int,
) -> list[dict]:
    """
    Lấy toàn bộ bảng của một tài liệu.
    Chuyển JSON trong SQLite về Python objects.
    """

    if document_id <= 0:
        raise ValueError("document_id không hợp lệ.")

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT *
            FROM extracted_tables
            WHERE document_id = ?
            ORDER BY page_number, table_number
            """,
            (document_id,),
        ).fetchall()

        results = []

        for row in rows:
            item = dict(row)

            for field in (
                "bbox_json",
                "headers_json",
                "header_rows_json",
                "raw_rows_json",
                "rows_json",
            ):
                value = item.pop(field)

                output_field = field.removesuffix("_json")

                item[output_field] = json.loads(value)

            results.append(item)

        return results

    finally:
        conn.close()
