
import json

from app.db import get_connection
from app.table_extraction.semantic_mapping_service import (
    run_semantic_mapping_for_table,
)


def _get_candidate_tables():
    """
    Lấy snapshot các bảng cần mapping.

    Không lấy lại danh sách trong lúc chạy để tránh
    bảng lỗi bị retry vô hạn trong cùng một lần chạy.
    """

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                t.id,
                t.document_id,
                t.page_number,
                t.table_number,
                t.headers_json,
                t.header_rows_json,
                t.rows_json,
                r.status AS mapping_status

            FROM extracted_tables AS t

            LEFT JOIN semantic_mapping_runs AS r
                ON r.extracted_table_id = t.id

            WHERE r.id IS NULL
               OR r.status IN (
                    'pending',
                    'failed',
                    'processing'
               )

            ORDER BY t.id
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def _count_completed_tables():
    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT COUNT(*)
            FROM semantic_mapping_runs
            WHERE status = 'completed'
        """).fetchone()

        return int(row[0] or 0)

    finally:
        conn.close()


def _mark_processing(table_id):
    conn = get_connection()

    try:
        with conn:
            conn.execute("""
                INSERT INTO semantic_mapping_runs (
                    extracted_table_id,
                    status,
                    error_message,
                    started_at,
                    completed_at,
                    updated_at
                )
                VALUES (
                    ?,
                    'processing',
                    NULL,
                    CURRENT_TIMESTAMP,
                    NULL,
                    CURRENT_TIMESTAMP
                )

                ON CONFLICT(extracted_table_id)
                DO UPDATE SET
                    status = 'processing',
                    error_message = NULL,
                    started_at = CURRENT_TIMESTAMP,
                    completed_at = NULL,
                    updated_at = CURRENT_TIMESTAMP
            """, (table_id,))

    finally:
        conn.close()


def _mark_completed(table_id, result):
    conn = get_connection()

    try:
        with conn:
            conn.execute("""
                INSERT INTO semantic_mapping_runs (
                    extracted_table_id,
                    status,
                    total_columns,
                    mapped_columns,
                    rule_mapped,
                    llm_suggested,
                    unmapped_columns,
                    error_message,
                    completed_at,
                    updated_at
                )
                VALUES (
                    ?,
                    'completed',
                    ?,
                    ?,
                    ?,
                    ?,
                    ?,
                    NULL,
                    CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP
                )

                ON CONFLICT(extracted_table_id)
                DO UPDATE SET
                    status = 'completed',
                    total_columns = excluded.total_columns,
                    mapped_columns = excluded.mapped_columns,
                    rule_mapped = excluded.rule_mapped,
                    llm_suggested = excluded.llm_suggested,
                    unmapped_columns = excluded.unmapped_columns,
                    error_message = NULL,
                    completed_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                table_id,
                result["total_columns"],
                result["mapped_columns"],
                result["rule_mapped"],
                result["llm_suggested"],
                result["unmapped_columns"],
            ))

    finally:
        conn.close()


def _mark_failed(table_id, error_message):
    conn = get_connection()

    try:
        with conn:
            conn.execute("""
                INSERT INTO semantic_mapping_runs (
                    extracted_table_id,
                    status,
                    error_message,
                    completed_at,
                    updated_at
                )
                VALUES (
                    ?,
                    'failed',
                    ?,
                    NULL,
                    CURRENT_TIMESTAMP
                )

                ON CONFLICT(extracted_table_id)
                DO UPDATE SET
                    status = 'failed',
                    error_message = excluded.error_message,
                    completed_at = NULL,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                table_id,
                str(error_message)[:4000],
            ))

    finally:
        conn.close()


def _parse_json_list(value, field_name, allow_empty=True):
    try:
        result = json.loads(value or "[]")
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError(
            f"{field_name} không phải JSON hợp lệ: {error}"
        ) from error

    if not isinstance(result, list):
        raise ValueError(
            f"{field_name} phải là JSON array."
        )

    if not allow_empty and not result:
        raise ValueError(
            f"{field_name} không được rỗng."
        )

    return result


def run_semantic_mapping_batch(batch_size=10):
    """
    Chạy semantic mapping cho các bảng đã trích xuất.

    Rule Engine và LLM được điều phối bởi
    run_semantic_mapping_for_table().

    Một bảng lỗi không làm dừng các bảng còn lại.
    """

    if (
        not isinstance(batch_size, int)
        or isinstance(batch_size, bool)
        or batch_size <= 0
    ):
        raise ValueError(
            "batch_size phải là số nguyên lớn hơn 0."
        )

    candidates = _get_candidate_tables()
    completed_before = _count_completed_tables()

    summary = {
        "processed": 0,
        "completed": 0,
        "failed": 0,
        "skipped": completed_before,
        "total_columns": 0,
        "mapped_columns": 0,
        "rule_mapped": 0,
        "llm_suggested": 0,
        "unmapped_columns": 0,
        "details": [],
    }

    if not candidates:
        print("Không có bảng cần semantic mapping.")
        return summary

    for start in range(0, len(candidates), batch_size):
        batch = candidates[start:start + batch_size]

        for table in batch:
            table_id = table["id"]

            summary["processed"] += 1

            print(
                f"\n[{summary['processed']}/{len(candidates)}] "
                f"Semantic mapping bảng ID={table_id}, "
                f"trang={table['page_number']}"
            )

            try:
                _mark_processing(table_id)

                headers = _parse_json_list(
                    table["headers_json"],
                    "headers_json",
                    allow_empty=False,
                )

                header_rows = _parse_json_list(
                    table["header_rows_json"],
                    "header_rows_json",
                )

                rows = _parse_json_list(
                    table["rows_json"],
                    "rows_json",
                )

                result = run_semantic_mapping_for_table(
                    extracted_table_id=table_id,
                    headers=headers,
                    header_rows=header_rows,
                    sample_rows=rows[:5],
                )

                _mark_completed(table_id, result)

                summary["completed"] += 1

                for key in (
                    "total_columns",
                    "mapped_columns",
                    "rule_mapped",
                    "llm_suggested",
                    "unmapped_columns",
                ):
                    summary[key] += result[key]

                summary["details"].append({
                    "extracted_table_id": table_id,
                    "status": "completed",
                    **result,
                })

                print(
                    f"Hoàn thành: "
                    f"{result['mapped_columns']}/"
                    f"{result['total_columns']} cột được mapping."
                )

            except Exception as error:
                error_message = str(error)

                try:
                    _mark_failed(table_id, error_message)
                except Exception as status_error:
                    error_message += (
                        f"; Không lưu được trạng thái lỗi: "
                        f"{status_error}"
                    )

                summary["failed"] += 1

                summary["details"].append({
                    "extracted_table_id": table_id,
                    "status": "failed",
                    "error": error_message,
                })

                print(f"LỖI: {error_message}")

    print("\n========== SEMANTIC MAPPING SUMMARY ==========")
    print(f"Đã xử lý: {summary['processed']}")
    print(f"Hoàn thành: {summary['completed']}")
    print(f"Thất bại: {summary['failed']}")
    print(f"Đã hoàn thành từ trước: {summary['skipped']}")
    print(f"Tổng số cột: {summary['total_columns']}")
    print(f"Đã mapping: {summary['mapped_columns']}")
    print(f"Rule Engine: {summary['rule_mapped']}")
    print(f"LLM đề xuất: {summary['llm_suggested']}")
    print(f"Chưa mapping: {summary['unmapped_columns']}")

    return summary
