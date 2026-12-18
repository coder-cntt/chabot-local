
import pytest

from fastapi.testclient import TestClient

from app.api import app


client = TestClient(app)


def test_chat_returns_answer_and_sources(monkeypatch):
    def fake_ask_rag(query, top_k):
        return {
            "query": query,
            "answer": "Nội dung trả lời [Nguồn 1].",
            "status": "success",
            "retrieval_count": 1,
            "documents": [
                {
                    "document_id": 1,
                    "filename": "test.pdf",
                }
            ],
            "sources": [
                {
                    "source_number": 1,
                    "filename": "test.pdf",
                    "page_number": 2,
                    "content": "Nội dung nguồn.",
                }
            ],
        }

    monkeypatch.setattr(
        "app.api.ask_rag",
        fake_ask_rag,
    )

    response = client.post(
        "/api/chat",
        json={
            "query": "Nội dung văn bản là gì?",
            "top_k": 5,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["answer"] == "Nội dung trả lời [Nguồn 1]."
    assert data["sources"][0]["filename"] == "test.pdf"
    assert data["sources"][0]["page_number"] == 2


def test_chat_rejects_empty_query():
    response = client.post(
        "/api/chat",
        json={
            "query": "   ",
            "top_k": 5,
        },
    )

    assert response.status_code == 400


def test_chat_rejects_invalid_top_k():
    response = client.post(
        "/api/chat",
        json={
            "query": "Câu hỏi kiểm thử",
            "top_k": 100,
        },
    )

    assert response.status_code == 422


def test_list_documents(monkeypatch):
    monkeypatch.setattr(
        "app.api.get_documents",
        lambda limit, offset: [
            {
                "id": 1,
                "filename": "test.pdf",
                "index_status": "indexed",
                "chunk_count": 10,
            }
        ],
    )

    response = client.get("/api/documents")

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["filename"] == "test.pdf"


def test_list_documents_rejects_invalid_limit():
    response = client.get("/api/documents?limit=500")

    assert response.status_code == 400


def test_upload_rejects_non_pdf():
    response = client.post(
        "/api/documents",
        files={
            "file": (
                "test.txt",
                b"not a pdf",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400


def test_upload_rejects_invalid_pdf_content():
    response = client.post(
        "/api/documents",
        files={
            "file": (
                "test.pdf",
                b"this is not a pdf",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400


def test_upload_ingests_valid_pdf(
    monkeypatch,
    tmp_path,
):
    from app import api

    monkeypatch.setattr(
        api,
        "PDF_STORAGE_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        api,
        "ensure_directories",
        lambda: tmp_path.mkdir(
            parents=True,
            exist_ok=True,
        ),
    )

    monkeypatch.setattr(
        api,
        "get_document_by_hash",
        lambda file_hash: None,
    )

    def fake_ingest(path):
        assert path.exists()
        assert path.read_bytes().startswith(b"%PDF-")

        return {
            "filename": path.name,
            "document_id": 10,
            "chunk_count": 5,
            "vector_count": 5,
            "status": "indexed",
            "message": "Lập chỉ mục thành công.",
            "pages_without_text": [],
        }

    monkeypatch.setattr(
        api,
        "ingest_pdf",
        fake_ingest,
    )

    response = client.post(
        "/api/documents",
        files={
            "file": (
                "sample.pdf",
                b"%PDF-1.7\nsample pdf content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "indexed"
    assert data["document_id"] == 10
    assert data["chunk_count"] == 5


def test_chat_rejects_untrusted_origin():
    response = client.post(
        "/api/chat",
        headers={
            "Origin": "https://untrusted.example",
        },
        json={
            "query": "Test",
        },
    )

    assert response.status_code == 403
