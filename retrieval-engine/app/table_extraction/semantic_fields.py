
import re

from app.db import get_connection


ALLOWED_DATA_TYPES = {
    "text",
    "number",
    "integer",
    "date",
    "datetime",
    "boolean",
}

ALLOWED_AGGREGATIONS = {
    "none",
    "sum",
    "avg",
    "count",
    "min",
    "max",
}


DEFAULT_SEMANTIC_FIELDS = [
    {
        "canonical_key": "reporting_period",
        "canonical_name": "Kỳ báo cáo",
        "description": "Tháng, quý hoặc năm báo cáo.",
        "data_type": "text",
        "aggregation_method": "none",
    },
    {
        "canonical_key": "report_date",
        "canonical_name": "Ngày báo cáo",
        "description": "Ngày lập hoặc phát hành báo cáo.",
        "data_type": "date",
        "aggregation_method": "none",
    },
    {
        "canonical_key": "implementation_date",
        "canonical_name": "Ngày triển khai",
        "description": "Ngày hoặc thời điểm triển khai công việc.",
        "data_type": "date",
        "aggregation_method": "none",
    },
    {
        "canonical_key": "implementing_unit",
        "canonical_name": "Đơn vị thực hiện",
        "description": "Đơn vị chịu trách nhiệm thực hiện.",
        "data_type": "text",
        "aggregation_method": "none",
    },
    {
        "canonical_key": "receiving_unit",
        "canonical_name": "Đơn vị tiếp nhận",
        "description": "Đơn vị tiếp nhận hồ sơ hoặc công việc.",
        "data_type": "text",
        "aggregation_method": "none",
    },
    {
        "canonical_key": "task_name",
        "canonical_name": "Tên nhiệm vụ",
        "description": "Tên nhiệm vụ hoặc nội dung công việc.",
        "data_type": "text",
        "aggregation_method": "none",
    },
    {
        "canonical_key": "document_count",
        "canonical_name": "Tổng số văn bản",
        "description": "Tổng số văn bản được thống kê.",
        "data_type": "integer",
        "aggregation_method": "sum",
    },
    {
        "canonical_key": "processed_document_count",
        "canonical_name": "Số văn bản đã xử lý",
        "description": "Số văn bản đã được xử lý.",
        "data_type": "integer",
        "aggregation_method": "sum",
    },
    {
        "canonical_key": "pending_document_count",
        "canonical_name": "Số văn bản chưa xử lý",
        "description": "Số văn bản đang chờ xử lý.",
        "data_type": "integer",
        "aggregation_method": "sum",
    },
    {
        "canonical_key": "completed_document_count",
        "canonical_name": "Số văn bản hoàn thành",
        "description": "Số văn bản đã hoàn thành.",
        "data_type": "integer",
        "aggregation_method": "sum",
    },
    {
        "canonical_key": "implementation_result",
        "canonical_name": "Kết quả thực hiện",
        "description": "Kết quả hoặc tình hình thực hiện.",
        "data_type": "text",
        "aggregation_method": "none",
    },
    {
        "canonical_key": "notes",
        "canonical_name": "Ghi chú",
        "description": "Thông tin ghi chú bổ sung.",
        "data_type": "text",
        "aggregation_method": "none",
    },
]


def _validate_field(field):
    key = field.get("canonical_key", "").strip()
    name = field.get("canonical_name", "").strip()
    data_type = field.get("data_type", "text")
    aggregation = field.get("aggregation_method", "none")

    if not re.fullmatch(r"[a-z][a-z0-9_]{1,99}", key):
        raise ValueError("canonical_key không hợp lệ.")

    if not name:
        raise ValueError("canonical_name không được để trống.")

    if data_type not in ALLOWED_DATA_TYPES:
        raise ValueError("data_type không hợp lệ.")

    if aggregation not in ALLOWED_AGGREGATIONS:
        raise ValueError("aggregation_method không hợp lệ.")


def seed_default_semantic_fields():
    """Thêm trường mặc định, không ghi đè dữ liệu đã có."""

    conn = get_connection()

    try:
        with conn:
            for field in DEFAULT_SEMANTIC_FIELDS:
                _validate_field(field)

                conn.execute(
                    """
                    INSERT OR IGNORE INTO semantic_fields (
                        canonical_key,
                        canonical_name,
                        description,
                        data_type,
                        aggregation_method
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        field["canonical_key"],
                        field["canonical_name"],
                        field["description"],
                        field["data_type"],
                        field["aggregation_method"],
                    ),
                )

        return len(DEFAULT_SEMANTIC_FIELDS)

    finally:
        conn.close()


def list_semantic_fields(active_only=True):
    conn = get_connection()

    try:
        if active_only:
            rows = conn.execute(
                """
                SELECT *
                FROM semantic_fields
                WHERE is_active = 1
                ORDER BY canonical_name
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT *
                FROM semantic_fields
                ORDER BY canonical_name
                """
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_semantic_field_by_key(canonical_key):
    conn = get_connection()

    try:
        row = conn.execute(
            """
            SELECT *
            FROM semantic_fields
            WHERE canonical_key = ?
              AND is_active = 1
            """,
            (canonical_key,),
        ).fetchone()

        return dict(row) if row else None

    finally:
        conn.close()


def create_semantic_field(
    canonical_key,
    canonical_name,
    description=None,
    data_type="text",
    aggregation_method="none",
    unit=None,
):
    field = {
        "canonical_key": canonical_key,
        "canonical_name": canonical_name,
        "data_type": data_type,
        "aggregation_method": aggregation_method,
    }
    _validate_field(field)

    conn = get_connection()

    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO semantic_fields (
                    canonical_key,
                    canonical_name,
                    description,
                    data_type,
                    aggregation_method,
                    unit
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    canonical_key.strip(),
                    canonical_name.strip(),
                    description,
                    data_type,
                    aggregation_method,
                    unit,
                ),
            )

            return cursor.lastrowid

    finally:
        conn.close()
