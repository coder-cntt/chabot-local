
import json
import sqlite3

from app.db import get_connection
from app.table_extraction.semantic_mapping_rules import map_table_columns
from app.table_extraction.semantic_mapping_llm import (
    suggest_column_mappings,
)


def _project_rows(rows, column_indexes):
    """Chỉ lấy các cột cần gửi sang LLM."""
    projected = []

    for row in (rows or []):
        if not isinstance(row, (list, tuple)):
            continue

        projected.append([
            row[index] if index < len(row) else None
            for index in column_indexes
        ])

    return projected


def _build_mappings(
    headers,
    header_rows=None,
    sample_rows=None,
):
    """
    Rule Engine trước, LLM chỉ xử lý các cột chưa được nhận diện.
    """

    rule_results = map_table_columns(headers)

    mappings = []
    unmatched_indexes = []

    for item in rule_results:
        mapping = item["mapping"]

        if mapping is None:
            unmatched_indexes.append(
                item["source_column_index"]
            )
        else:
            mappings.append(mapping)

    if not unmatched_indexes:
        return mappings

    unmatched_headers = [
        headers[index]
        for index in unmatched_indexes
    ]

    unmatched_header_rows = _project_rows(
        header_rows,
        unmatched_indexes,
    )

    unmatched_sample_rows = _project_rows(
        sample_rows,
        unmatched_indexes,
    )

    llm_results = suggest_column_mappings(
        headers=unmatched_headers,
        header_rows=unmatched_header_rows,
        sample_rows=unmatched_sample_rows,
    )

    # Chuyển chỉ số cột từ danh sách rút gọn về chỉ số gốc.
    for item in llm_results:
        local_index = item["source_column_index"]

        if not 0 <= local_index < len(unmatched_indexes):
            raise ValueError(
                f"LLM trả về index ngoài phạm vi: {local_index}"
            )

        original_index = unmatched_indexes[local_index]

        item["source_column_index"] = original_index
        item["source_column_name"] = str(
            headers[original_index]
        ).strip()

        mappings.append(item)

    return sorted(
        mappings,
        key=lambda item: item["source_column_index"],
    )


def save_table_column_mappings(
    extracted_table_id,
    mappings,
):
    """
    Thay thế toàn bộ mapping của một bảng trong một transaction.
    """

    with get_connection() as conn:
        table = conn.execute(
            """
            SELECT id
            FROM extracted_tables
            WHERE id = ?
            """,
            (extracted_table_id,),
        ).fetchone()

        if table is None:
            raise ValueError(
                f"Không tìm thấy extracted_table_id={extracted_table_id}"
            )

        # Kiểm tra dữ liệu trước khi xóa mapping cũ.
        seen_indexes = set()

        for item in mappings:
            index = item.get("source_column_index")

            if (
                not isinstance(index, int)
                or isinstance(index, bool)
                or index < 0
                or index in seen_indexes
            ):
                raise ValueError(
                    f"source_column_index không hợp lệ hoặc bị trùng: {index}"
                )

            seen_indexes.add(index)

            if not item.get("semantic_field_id"):
                raise ValueError(
                    "Mapping thiếu semantic_field_id."
                )

            if item.get("mapping_method") not in {
                "rule", "llm", "manual"
            }:
                raise ValueError(
                    "mapping_method không hợp lệ."
                )

            if item.get("status") not in {
                "suggested", "approved", "rejected"
            }:
                raise ValueError(
                    "status không hợp lệ."
                )

            confidence = item.get("confidence")

            if (
                not isinstance(confidence, (int, float))
                or isinstance(confidence, bool)
                or not 0 <= confidence <= 1
            ):
                raise ValueError(
                    "confidence phải nằm trong khoảng 0 đến 1."
                )

        conn.execute(
            """
            DELETE FROM table_column_mappings
            WHERE extracted_table_id = ?
            """,
            (extracted_table_id,),
        )

        for item in mappings:
            evidence_json = json.dumps(
                item.get("evidence", {}),
                ensure_ascii=False,
            )

            conn.execute(
                """
                INSERT INTO table_column_mappings (
                    extracted_table_id,
                    source_column_index,
                    source_column_name,
                    semantic_field_id,
                    confidence,
                    mapping_method,
                    status,
                    evidence_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    extracted_table_id,
                    item["source_column_index"],
                    item["source_column_name"],
                    item["semantic_field_id"],
                    float(item["confidence"]),
                    item["mapping_method"],
                    item["status"],
                    evidence_json,
                ),
            )

        return len(mappings)


def get_table_column_mappings(extracted_table_id):
    """Lấy mapping của một bảng, kèm thông tin semantic field."""

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                m.id,
                m.extracted_table_id,
                m.source_column_index,
                m.source_column_name,
                m.semantic_field_id,
                m.confidence,
                m.mapping_method,
                m.status,
                m.evidence_json,
                s.canonical_key,
                s.canonical_name,
                s.data_type,
                s.unit,
                s.aggregation_method
            FROM table_column_mappings AS m
            JOIN semantic_fields AS s
                ON s.id = m.semantic_field_id
            WHERE m.extracted_table_id = ?
            ORDER BY m.source_column_index
            """,
            (extracted_table_id,),
        ).fetchall()

    results = []

    for row in rows:
        item = dict(row)

        try:
            item["evidence"] = json.loads(
                item.pop("evidence_json") or "{}"
            )
        except (TypeError, json.JSONDecodeError):
            item["evidence"] = {}

        results.append(item)

    return results


def run_semantic_mapping_for_table(
    extracted_table_id,
    headers,
    header_rows=None,
    sample_rows=None,
):
    """
    Chạy toàn bộ quy trình semantic mapping cho một bảng.
    """

    if not isinstance(headers, list) or not headers:
        raise ValueError("headers phải là list không rỗng.")

    mappings = _build_mappings(
        headers=headers,
        header_rows=header_rows,
        sample_rows=sample_rows,
    )

    saved_count = save_table_column_mappings(
        extracted_table_id=extracted_table_id,
        mappings=mappings,
    )

    return {
        "extracted_table_id": extracted_table_id,
        "total_columns": len(headers),
        "mapped_columns": saved_count,
        "unmapped_columns": len(headers) - saved_count,
        "rule_mapped": sum(
            item["mapping_method"] == "rule"
            for item in mappings
        ),
        "llm_suggested": sum(
            item["mapping_method"] == "llm"
            for item in mappings
        ),
    }
