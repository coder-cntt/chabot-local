
import sqlite3

import pytest

import app.db as db

from app.table_extraction.semantic_fields import (
    create_semantic_field,
    get_semantic_field_by_key,
    list_semantic_fields,
    seed_default_semantic_fields,
)

from app.table_extraction.semantic_mapping_rules import (
    map_table_columns,
    match_column_name,
    normalize_column_name,
)


@pytest.fixture
def temporary_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        db,
        "SQLITE_DB_PATH",
        tmp_path / "test_rag.db",
    )

    db.initialize_database()
    seed_default_semantic_fields()

    yield


def test_seed_default_fields_is_idempotent(temporary_database):
    first_count = len(list_semantic_fields())
    seed_default_semantic_fields()
    second_count = len(list_semantic_fields())

    assert first_count == second_count
    assert first_count > 0


def test_get_semantic_field_by_key(temporary_database):
    field = get_semantic_field_by_key("implementing_unit")

    assert field is not None
    assert field["canonical_name"] == "Đơn vị thực hiện"
    assert field["data_type"] == "text"


def test_create_custom_semantic_field(temporary_database):
    field_id = create_semantic_field(
        canonical_key="approved_budget",
        canonical_name="Kinh phí được duyệt",
        description="Tổng kinh phí được phê duyệt.",
        data_type="number",
        aggregation_method="sum",
        unit="VND",
    )

    assert field_id > 0

    field = get_semantic_field_by_key("approved_budget")

    assert field["canonical_name"] == "Kinh phí được duyệt"
    assert field["aggregation_method"] == "sum"
    assert field["unit"] == "VND"


def test_create_duplicate_semantic_field_fails(
    temporary_database,
):
    with pytest.raises(sqlite3.IntegrityError):
        create_semantic_field(
            canonical_key="implementing_unit",
            canonical_name="Đơn vị khác",
        )


def test_create_semantic_field_rejects_invalid_key(
    temporary_database,
):
    with pytest.raises(ValueError):
        create_semantic_field(
            canonical_key="Invalid Key",
            canonical_name="Trường không hợp lệ",
        )


def test_normalize_vietnamese_column_name():
    assert normalize_column_name(
        "  ĐƠN VỊ   THỰC HIỆN  "
    ) == "don vi thuc hien"

    assert normalize_column_name(
        "Số văn bản đã xử lý"
    ) == "so van ban da xu ly"

    assert normalize_column_name(None) == ""


def test_rule_matches_known_alias(temporary_database):
    result = match_column_name("Đơn vị triển khai")

    assert result is not None
    assert result["canonical_key"] == "implementing_unit"
    assert result["mapping_method"] == "rule"
    assert result["status"] == "approved"
    assert result["confidence"] == 1.0


def test_rule_does_not_guess_unknown_column(
    temporary_database,
):
    result = match_column_name("Đơn vị")

    assert result is None


def test_rule_does_not_match_inactive_field(
    temporary_database,
):
    conn = db.get_connection()

    try:
        with conn:
            conn.execute(
                """
                UPDATE semantic_fields
                SET is_active = 0
                WHERE canonical_key = ?
                """,
                ("implementing_unit",),
            )
    finally:
        conn.close()

    assert match_column_name("Đơn vị thực hiện") is None


def test_map_table_columns_preserves_column_order(
    temporary_database,
):
    headers = [
        "STT",
        "Đơn vị thực hiện",
        "Số văn bản đã xử lý",
        "Ghi chú",
    ]

    results = map_table_columns(headers)

    assert len(results) == 4

    assert [
        item["source_column_index"]
        for item in results
    ] == [0, 1, 2, 3]

    assert results[0]["mapping"] is None

    assert (
        results[1]["mapping"]["canonical_key"]
        == "implementing_unit"
    )

    assert (
        results[2]["mapping"]["canonical_key"]
        == "processed_document_count"
    )

    assert (
        results[3]["mapping"]["canonical_key"]
        == "notes"
    )
