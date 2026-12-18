
import pytest

import app.db as db

from app.table_extraction.table_storage import (
    save_extracted_tables,
    get_tables_for_document,
)


@pytest.fixture
def temporary_database(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DATA_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        db,
        "SQLITE_DB_PATH",
        tmp_path / "test_rag.db",
    )

    db.initialize_database()

    conn = db.get_connection()

    with conn:
        conn.execute(
            """
            INSERT INTO documents (
                filename,
                file_type,
                file_path,
                file_hash
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                "report.pdf",
                "pdf",
                "report.pdf",
                "test-hash",
            ),
        )

    conn.close()

    yield


def sample_table():

    return {
        "page_number": 1,
        "table_number": 1,
        "bbox": [50, 50, 550, 230],

        "headers": [
            "Đơn vị",
            "Tiếp nhận",
            "Đã xử lý",
        ],

        "header_rows": [
            ["Đơn vị", "Tiếp nhận", "Đã xử lý"],
        ],

        "raw_rows": [
            ["Đơn vị", "Tiếp nhận", "Đã xử lý"],
            ["A", "100", "80"],
            ["B", "120", None],
        ],

        "rows": [
            ["A", "100", "80"],
            ["B", "120", None],
        ],

        "header_row_count": 1,
        "fill_merged_headers": False,

        "column_count": 3,
        "row_count": 2,
    }


def test_save_and_read_extracted_tables(
    temporary_database,
):

    tables = [sample_table()]

    saved_count = save_extracted_tables(
        document_id=1,
        tables=tables,
    )

    assert saved_count == 1

    results = get_tables_for_document(1)

    assert len(results) == 1

    table = results[0]

    assert table["headers"] == [
        "Đơn vị",
        "Tiếp nhận",
        "Đã xử lý",
    ]

    assert table["rows"][1] == [
        "B",
        "120",
        None,
    ]

    assert table["column_count"] == 3
    assert table["row_count"] == 2


def test_save_tables_replaces_old_data(
    temporary_database,
):

    save_extracted_tables(
        1,
        [sample_table()],
    )

    updated_table = sample_table()
    updated_table["table_number"] = 2

    save_extracted_tables(
        1,
        [updated_table],
    )

    results = get_tables_for_document(1)

    assert len(results) == 1
    assert results[0]["table_number"] == 2


def test_save_tables_rejects_unknown_document(
    temporary_database,
):

    with pytest.raises(ValueError):

        save_extracted_tables(
            999,
            [sample_table()],
        )


def test_save_empty_tables_clears_document_tables(
    temporary_database,
):

    save_extracted_tables(
        1,
        [sample_table()],
    )

    save_extracted_tables(1, [])

    assert get_tables_for_document(1) == []
    conn = db.get_connection()
    try:
        document = conn.execute(
            """
            SELECT table_extraction_status,
                table_extraction_error,
                tables_extracted_at
            FROM documents
            WHERE id = ?
            """,
            (1,),
        ).fetchone()

        assert document["table_extraction_status"] == "completed"
        assert document["table_extraction_error"] is None
        assert document["tables_extracted_at"] is not None
    finally:
        conn.close()