
import sqlite3

import pytest

import app.db as db


@pytest.fixture
def temporary_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        db,
        "SQLITE_DB_PATH",
        tmp_path / "test_rag.db",
    )

    db.initialize_database()
    yield


def test_semantic_mapping_tables_and_columns_exist(
    temporary_database,
):
    conn = db.get_connection()

    try:
        semantic_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(semantic_fields)"
            ).fetchall()
        }

        mapping_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(table_column_mappings)"
            ).fetchall()
        }

        assert {
            "id",
            "canonical_key",
            "canonical_name",
            "description",
            "data_type",
            "unit",
            "aggregation_method",
            "is_active",
            "created_at",
            "updated_at",
        }.issubset(semantic_columns)

        assert {
            "id",
            "extracted_table_id",
            "source_column_index",
            "source_column_name",
            "semantic_field_id",
            "confidence",
            "mapping_method",
            "status",
            "evidence_json",
            "created_at",
            "updated_at",
        }.issubset(mapping_columns)

    finally:
        conn.close()


def test_initialize_database_is_idempotent(
    temporary_database,
):
    # Chạy lại nhiều lần không được lỗi hoặc tạo trùng bảng.
    db.initialize_database()
    db.initialize_database()

    conn = db.get_connection()

    try:
        rows = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name IN (
                  'semantic_fields',
                  'table_column_mappings'
              )
        """).fetchall()

        table_names = {row["name"] for row in rows}

        assert table_names == {
            "semantic_fields",
            "table_column_mappings",
        }

    finally:
        conn.close()


def test_semantic_mapping_constraints(
    temporary_database,
):
    conn = db.get_connection()

    try:
        with conn:
            conn.execute("""
                INSERT INTO semantic_fields (
                    canonical_key,
                    canonical_name
                )
                VALUES (?, ?)
            """, (
                "implementation_date",
                "Ngày triển khai",
            ))

        with pytest.raises(sqlite3.IntegrityError):
            with conn:
                conn.execute("""
                    INSERT INTO semantic_fields (
                        canonical_key,
                        canonical_name
                    )
                    VALUES (?, ?)
                """, (
                    "implementation_date",
                    "Ngày thực hiện",
                ))

        with pytest.raises(sqlite3.IntegrityError):
            with conn:
                conn.execute("""
                    INSERT INTO semantic_fields (
                        canonical_key,
                        canonical_name,
                        data_type
                    )
                    VALUES (?, ?, ?)
                """, (
                    "invalid_field",
                    "Trường không hợp lệ",
                    "unknown",
                ))

    finally:
        conn.close()
