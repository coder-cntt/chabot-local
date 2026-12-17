
from pathlib import Path

import app.ingestion as ingestion


def test_ingest_pdf_saves_extracted_tables(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "report.pdf"
    pdf_path.write_bytes(b"fake pdf")

    extracted_tables = [
        {
            "page_number": 1,
            "table_number": 1,
            "bbox": [50, 50, 550, 230],
            "headers": ["Đơn vị", "Số lượng"],
            "header_rows": [["Đơn vị", "Số lượng"]],
            "raw_rows": [
                ["Đơn vị", "Số lượng"],
                ["A", "100"],
            ],
            "rows": [["A", "100"]],
            "header_row_count": 1,
            "fill_merged_headers": False,
            "column_count": 2,
            "row_count": 1,
        }
    ]

    saved_tables = []
    updated_status = []

    monkeypatch.setattr(
        ingestion,
        "calculate_file_hash",
        lambda path: "test-hash",
    )

    monkeypatch.setattr(
        ingestion,
        "get_document_by_hash",
        lambda file_hash: None,
    )

    monkeypatch.setattr(
        ingestion,
        "extract_tables_from_pdf",
        lambda path: extracted_tables,
    )

    monkeypatch.setattr(
        ingestion,
        "prepare_pdf_chunks_with_report",
        lambda path: (
            [
                {
                    "chunk_index": 0,
                    "content": "Nội dung báo cáo",
                    "page_number": 1,
                    "section_title": None,
                }
            ],
            [],
        ),
    )

    monkeypatch.setattr(
        ingestion,
        "insert_document_with_chunks",
        lambda **kwargs: (
            1,
            [
                {
                    "id": 1,
                    "document_id": 1,
                    "chunk_index": 0,
                    "content": "Nội dung báo cáo",
                    "page_number": 1,
                    "section_title": None,
                }
            ],
        ),
    )

    def fake_save_tables(document_id, tables):
        saved_tables.append((document_id, tables))
        return len(tables)

    monkeypatch.setattr(
        ingestion,
        "save_extracted_tables",
        fake_save_tables,
    )

    class FakeVectorStore:

        def upsert_chunks(self, chunks, batch_size):
            return len(chunks)

    monkeypatch.setattr(
        ingestion,
        "get_qdrant_store",
        lambda: FakeVectorStore(),
    )

    monkeypatch.setattr(
        ingestion,
        "update_document_index_status",
        lambda document_id, status, error_message=None:
            updated_status.append(status),
    )

    result = ingestion.ingest_pdf(str(pdf_path))

    assert result["status"] == "indexed"
    assert result["table_count"] == 1
    assert result["chunk_count"] == 1

    assert len(saved_tables) == 1
    assert saved_tables[0][0] == 1
    assert saved_tables[0][1] == extracted_tables

    assert updated_status == ["indexed"]


def test_ingest_indexed_document_skips_table_extraction(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "existing.pdf"
    pdf_path.write_bytes(b"fake pdf")

    monkeypatch.setattr(
        ingestion,
        "calculate_file_hash",
        lambda path: "existing-hash",
    )

    monkeypatch.setattr(
        ingestion,
        "get_document_by_hash",
        lambda file_hash: {
            "id": 10,
            "index_status": "indexed",
        },
    )

    def should_not_extract(path):
        raise AssertionError(
            "Không được trích xuất lại PDF đã indexed."
        )

    monkeypatch.setattr(
        ingestion,
        "extract_tables_from_pdf",
        should_not_extract,
    )

    result = ingestion.ingest_pdf(str(pdf_path))

    assert result["status"] == "skipped"
    assert result["document_id"] == 10
