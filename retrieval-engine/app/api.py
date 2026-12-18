
import hashlib
import os
import re
import uuid
import urllib.request
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.requests import Request

from app.config import (
    PDF_STORAGE_DIR,
    LLM_BASE_URL,
)
from app.config import ensure_directories

from app.db import (
    initialize_database,
    get_document_by_hash,
    get_document_statistics,
)

from app.ingestion import (
    ingest_pdf,
    NoExtractableTextError,
)

from app.rag_service import ask_rag
from app.document_manager import (
    get_documents,
    get_statistics,
    delete_document,
)


API_HOST = "127.0.0.1"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024

ALLOWED_ORIGINS = {
    # Swagger / API local
    "http://localhost:8765",
    "http://127.0.0.1:8765",

    # React Vite
    "http://localhost:5173",
    "http://127.0.0.1:5173",

    # Tauri
    "tauri://localhost",
    "http://tauri.localhost",
    "https://tauri.localhost",
}

app = FastAPI(
    title="Offline RAG API",
    description="API nội bộ cho chatbot hỏi đáp tài liệu PDF.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def verify_local_origin(
    request: Request,
    call_next,
):
    """
    Chặn các website bên ngoài gọi API thay đổi dữ liệu.
    API vẫn chỉ bind trên loopback.
    """

    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("origin")

        if origin and origin not in ALLOWED_ORIGINS:
            return JSONResponse(
                status_code=403,
                content={
                    "detail": "Origin không được phép."
                },
            )

    return await call_next(request)


class ChatRequest(BaseModel):
    query: str = Field(
        min_length=1,
        max_length=4000,
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
    )


def check_llm_health():
    """
    Kiểm tra llama.cpp server qua endpoint health.
    Không gửi nội dung tài liệu hoặc câu hỏi.
    """

    try:
        request = urllib.request.Request(
            f"{LLM_BASE_URL}/health",
            method="GET",
        )

        with urllib.request.urlopen(
            request,
            timeout=2,
        ) as response:
            return response.status == 200

    except Exception:
        return False


@app.get("/api/health")
def health_check():
    components = {
        "api": True,
        "database": False,
        "qdrant": False,
        "llm": check_llm_health(),
    }

    try:
        initialize_database()
        get_document_statistics()
        components["database"] = True
    except Exception:
        pass

    try:
        from app.qdrant_store import get_qdrant_store

        get_qdrant_store().count()
        components["qdrant"] = True
    except Exception:
        pass

    ready = all(components.values())

    return {
        "status": "ready" if ready else "degraded",
        "components": components,
    }


@app.get("/api/documents")
def list_documents(
    limit: int = 50,
    offset: int = 0,
):
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="limit phải nằm trong khoảng 1 đến 100.",
        )

    if offset < 0:
        raise HTTPException(
            status_code=400,
            detail="offset không được âm.",
        )

    try:
        return {
            "items": get_documents(
                limit=limit,
                offset=offset,
            ),
            "limit": limit,
            "offset": offset,
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Không thể lấy danh sách tài liệu: {error}",
        ) from error


@app.get("/api/documents/stats")
def document_statistics():
    try:
        return get_statistics()

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Không thể lấy thống kê tài liệu: {error}",
        ) from error


def _safe_filename(filename):
    """
    Chỉ lấy tên file, loại bỏ đường dẫn và ký tự điều khiển.
    """

    name = (filename or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()

    if not name:
        name = "document.pdf"

    if not name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Chỉ chấp nhận file PDF.",
        )

    return name[:150]


@app.post("/api/documents")
def upload_document(
    file: UploadFile = File(...),
):
    """
    Nhận PDF, lưu vào thư viện tài liệu rồi lập chỉ mục.

    Không nhận đường dẫn file do frontend gửi lên.
    Không cho phép frontend truy cập tùy ý filesystem.
    """

    filename = _safe_filename(file.filename)

    ensure_directories()

    temp_path = PDF_STORAGE_DIR / f".upload-{uuid.uuid4().hex}.tmp"
    stored_path = None
    created_new_file = False

    digest = hashlib.sha256()
    total_bytes = 0
    prefix = bytearray()

    try:
        with open(temp_path, "wb") as output:
            while True:
                block = file.file.read(64 * 1024)

                if not block:
                    break

                total_bytes += len(block)

                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="File PDF vượt quá giới hạn 50 MB.",
                    )

                if len(prefix) < 1024:
                    prefix.extend(block[:1024 - len(prefix)])

                digest.update(block)
                output.write(block)

        if total_bytes == 0:
            raise HTTPException(
                status_code=400,
                detail="File tải lên đang rỗng.",
            )

        if b"%PDF-" not in prefix:
            raise HTTPException(
                status_code=400,
                detail="Nội dung file không phải PDF hợp lệ.",
            )

        file_hash = digest.hexdigest()

        # Nếu tài liệu đã tồn tại, dùng lại file gốc.
        existing = get_document_by_hash(file_hash)

        if existing:
            existing_path = Path(
                existing.get("file_path") or ""
            )

            temp_path.unlink(missing_ok=True)

            if not existing_path.is_file():
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Tài liệu đã có trong cơ sở dữ liệu "
                        "nhưng file gốc không còn tồn tại. "
                        "Cần xử lý bản ghi cũ trước khi nhập lại."
                    ),
                )

            stored_path = existing_path

        else:
            stored_path = (
                PDF_STORAGE_DIR
                / f"{file_hash[:16]}_{filename}"
            )

            os.replace(temp_path, stored_path)
            created_new_file = True

        result = ingest_pdf(stored_path)

        # Nếu là file mới nhưng nội dung đã được lập chỉ mục,
        # không giữ thêm một bản sao.
        if result.get("status") == "skipped" and created_new_file:
            stored_path.unlink(missing_ok=True)

        return {
            "status": result["status"],
            "filename": result["filename"],
            "document_id": result.get("document_id"),
            "chunk_count": result.get("chunk_count", 0),
            "vector_count": result.get("vector_count", 0),
            "message": result.get("message"),
            "pages_without_text": result.get(
                "pages_without_text", []
            ),
        }

    except NoExtractableTextError as error:
        if created_new_file and stored_path:
            stored_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=422,
            detail={
                "code": "no_extractable_text",
                "message": str(error),
                "pages_without_text": error.pages_without_text,
            },
        ) from error

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=(
                "Không thể lập chỉ mục PDF. "
                f"{type(error).__name__}: {error}"
            ),
        ) from error

    finally:
        temp_path.unlink(missing_ok=True)
        file.file.close()


@app.post("/api/chat")
def chat(request: ChatRequest):
    query = request.query.strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="Câu hỏi không được để trống.",
        )

    try:
        result = ask_rag(
            query=query,
            top_k=request.top_k,
        )

        return {
            "query": result["query"],
            "answer": result["answer"],
            "status": result["status"],
            "retrieval_count": result["retrieval_count"],
            "documents": result["documents"],
            "sources": result["sources"],
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=(
                "Không thể hoàn thành câu hỏi. "
                f"{type(error).__name__}: {error}"
            ),
        ) from error


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: int):
    if document_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="document_id không hợp lệ.",
        )

    try:
        return delete_document(document_id)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Không thể xóa tài liệu: {error}",
        ) from error
