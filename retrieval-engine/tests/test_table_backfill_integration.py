
import sqlite3

import pytest

import app.db as db
from app.table_extraction import table_backfill
from app.table_extraction.table_storage import get_tables_for_document


@pytest.fixture
def integration_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "SQLITE_DB_PATH", tmp_path / "test_rag.db")

    db.initialize_database()
    return tmp_path


def create_indexed_pdf(integration_db, filename="report.pdf"):
    pdf_path = integration_db / filename

    # Backfill chỉ cần file tồn tại vì extractor sẽ được mock.
    pdf_path.write_bytes(b"%PDF-test-content")

    conn = db.get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO documents (
                    filename,
                    file_type,
                    file_path,
                    file_hash,
                    index_status,
                    table_extraction_status
                )
                VALUES (?, 'pdf', ?, ?, 'indexed', 'pending')
                """,
                (filename, str(pdf_path), f"hash-{filename}"),
            )
        return cursor.lastrowid
    finally:
        conn.close()


def get_document_status(document_id):
    conn = db.get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                index_status,
                table_extraction_status,
                table_extraction_error,
                tables_extracted_at
            FROM documents
            WHERE id = ?
            """,
            (document_id,),
        ).fetchone()

        return dict(row)
    finally:
        conn.close()


def sample_table():
    return {
        "page_number": 1,
        "table_number": 1,
        "bbox": [50, 50, 550, 230],
        "headers": ["Đơn vị", "Tiếp nhận"],
        "header_rows": [["Đơn vị", "Tiếp nhận"]],
        "raw_rows": [
            ["Đơn vị", "Tiếp nhận"],
            ["A", "100"],
        ],
        "rows": [["A", "100"]],
        "header_row_count": 1,
        "fill_merged_headers": False,
        "column_count": 2,
        "row_count": 1,
    }


def test_backfill_with_tables_persists_data_and_completes(
    integration_db, monkeypatch
):
    document_id = create_indexed_pdf(integration_db)

    monkeypatch.setattr(
        table_backfill,
        "extract_tables_from_pdf",
        lambda path: [sample_table()],
    )

    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 1
    assert result["completed"] == 1
    assert result["with_tables"] == 1
    assert result["without_tables"] == 0
    assert result["failed"] == 0

    tables = get_tables_for_document(document_id)
    assert len(tables) == 1
    assert tables[0]["headers"] == ["Đơn vị", "Tiếp nhận"]
    assert tables[0]["rows"] == [["A", "100"]]

    status = get_document_status(document_id)
    assert status["index_status"] == "indexed"
    assert status["table_extraction_status"] == "completed"
    assert status["table_extraction_error"] is None
    assert status["tables_extracted_at"] is not None


def test_backfill_without_tables_completes_with_zero_tables(
    integration_db, monkeypatch
):
    document_id = create_indexed_pdf(integration_db)

    monkeypatch.setattr(
        table_backfill,
        "extract_tables_from_pdf",
        lambda path: [],
    )

    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 1
    assert result["completed"] == 1
    assert result["with_tables"] == 0
    assert result["without_tables"] == 1
    assert result["failed"] == 0

    assert get_tables_for_document(document_id) == []

    status = get_document_status(document_id)
    assert status["table_extraction_status"] == "completed"
    assert status["table_extraction_error"] is None
    assert status["tables_extracted_at"] is not None


def test_backfill_extraction_error_persists_failed_status(
    integration_db, monkeypatch
):
    document_id = create_indexed_pdf(integration_db)

    def raise_extraction_error(path):
        raise RuntimeError("PDF extraction integration error")

    monkeypatch.setattr(
        table_backfill,
        "extract_tables_from_pdf",
        raise_extraction_error,
    )

    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 1
    assert result["completed"] == 0
    assert result["failed"] == 1

    assert get_tables_for_document(document_id) == []

    status = get_document_status(document_id)
    assert status["table_extraction_status"] == "failed"
    assert "PDF extraction integration error" in (
        status["table_extraction_error"]
    )
    assert status["tables_extracted_at"] is None


def test_backfill_with_no_pending_documents_returns_zero_summary(
    integration_db,
):
    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 0
    assert result["completed"] == 0
    assert result["with_tables"] == 0
    assert result["without_tables"] == 0
    assert result["failed"] == 0
    assert result["details"] == []
