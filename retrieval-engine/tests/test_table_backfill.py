
from pathlib import Path

import pytest

from app.table_extraction import table_backfill


@pytest.fixture
def fake_document():
    return {
        "id": 1,
        "filename": "test.pdf",
        "file_path": "fake_test.pdf",
        "table_extraction_status": "pending",
    }


def test_backfill_pdf_with_tables_saves_tables_and_completes(
    monkeypatch, fake_document
):
    saved = {}

    monkeypatch.setattr(
        table_backfill,
        "list_documents_for_table_backfill",
        lambda limit, offset: [fake_document] if not saved else [],
    )

    monkeypatch.setattr(
        table_backfill,
        "update_document_table_extraction_status",
        lambda document_id, status, error_message=None: None,
    )

    monkeypatch.setattr(
        Path,
        "exists",
        lambda self: True,
    )

    tables = [{"page": 1, "headers": ["Tên", "Số lượng"], "rows": [["A", "10"]]}]

    monkeypatch.setattr(
        table_backfill,
        "extract_tables_from_pdf",
        lambda pdf_path: tables,
    )

    def fake_save(document_id, extracted_tables):
        saved["document_id"] = document_id
        saved["tables"] = extracted_tables
        return len(extracted_tables)

    monkeypatch.setattr(
        table_backfill,
        "save_extracted_tables",
        fake_save,
    )

    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 1
    assert result["completed"] == 1
    assert result["with_tables"] == 1
    assert result["without_tables"] == 0
    assert result["failed"] == 0
    assert saved["document_id"] == 1
    assert saved["tables"] == tables
    assert result["details"][0]["status"] == "completed"


def test_backfill_pdf_without_tables_completes(
    monkeypatch, fake_document
):
    saved = {}

    monkeypatch.setattr(
        table_backfill,
        "list_documents_for_table_backfill",
        lambda limit, offset: [fake_document] if not saved else [],
    )

    monkeypatch.setattr(
        table_backfill,
        "update_document_table_extraction_status",
        lambda document_id, status, error_message=None: None,
    )

    monkeypatch.setattr(
        Path,
        "exists",
        lambda self: True,
    )

    monkeypatch.setattr(
        table_backfill,
        "extract_tables_from_pdf",
        lambda pdf_path: [],
    )

    def fake_save(document_id, extracted_tables):
        saved["document_id"] = document_id
        saved["tables"] = extracted_tables
        return 0

    monkeypatch.setattr(
        table_backfill,
        "save_extracted_tables",
        fake_save,
    )

    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 1
    assert result["completed"] == 1
    assert result["with_tables"] == 0
    assert result["without_tables"] == 1
    assert result["failed"] == 0
    assert saved["tables"] == []
    assert result["details"][0]["table_count"] == 0


def test_backfill_extraction_error_marks_document_failed(
    monkeypatch, fake_document
):
    status_updates = {}

    monkeypatch.setattr(
        table_backfill,
        "list_documents_for_table_backfill",
        lambda limit, offset: (
            [fake_document] if not status_updates.get("finished") else []
        ),
    )

    def fake_update(document_id, status, error_message=None):
        if status == "failed":
            status_updates["status"] = status
            status_updates["error"] = error_message
            status_updates["finished"] = True

    monkeypatch.setattr(
        table_backfill,
        "update_document_table_extraction_status",
        fake_update,
    )

    monkeypatch.setattr(
        Path,
        "exists",
        lambda self: True,
    )

    def fake_extract(pdf_path):
        raise RuntimeError("PDF extraction error")

    monkeypatch.setattr(
        table_backfill,
        "extract_tables_from_pdf",
        fake_extract,
    )

    monkeypatch.setattr(
        table_backfill,
        "save_extracted_tables",
        lambda document_id, tables: pytest.fail(
            "Không được lưu bảng khi trích xuất thất bại"
        ),
    )

    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 1
    assert result["completed"] == 0
    assert result["failed"] == 1
    assert status_updates["status"] == "failed"
    assert "PDF extraction error" in status_updates["error"]
    assert result["details"][0]["status"] == "failed"


def test_backfill_no_pending_documents_returns_zero_summary(monkeypatch):
    monkeypatch.setattr(
        table_backfill,
        "list_documents_for_table_backfill",
        lambda limit, offset: [],
    )

    result = table_backfill.backfill_document_tables(batch_size=10)

    assert result["processed"] == 0
    assert result["completed"] == 0
    assert result["with_tables"] == 0
    assert result["without_tables"] == 0
    assert result["failed"] == 0
    assert result["details"] == []
