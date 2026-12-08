
import hashlib
from pathlib import Path

from app.db import (
    initialize_database,
    insert_document_with_chunks,
    get_document_by_hash,
    get_chunks_for_document,
    update_document_index_status,
)

from app.pdf_extractor import extract_pdf
from app.text_cleaner import clean_text
from app.chunker import chunk_pages
from app.qdrant_store import get_qdrant_store


def calculate_file_hash(file_path):
    """Tính SHA256 theo từng khối dữ liệu."""

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        while True:
            block = file.read(1024 * 1024)

            if not block:
                break

            sha256.update(block)

    return sha256.hexdigest()


def prepare_pdf_chunks(file_path):
    """PDF -> Text -> Clean -> Chunks."""

    pages = extract_pdf(str(file_path))

    cleaned_pages = []

    for page in pages:
        cleaned_text = clean_text(page["text"])

        if cleaned_text:
            cleaned_pages.append({
                "page_number": page["page_number"],
                "text": cleaned_text,
            })

    if not cleaned_pages:
        raise ValueError(
            "Không tìm thấy nội dung văn bản hợp lệ trong PDF."
        )

    chunks = chunk_pages(cleaned_pages)

    if not chunks:
        raise ValueError(
            "Không tạo được chunks từ tài liệu PDF."
        )

    return chunks


def ingest_pdf(file_path):
    """
    Tiếp nhận một PDF.

    - Kiểm tra file trùng bằng SHA256.
    - Lưu document và chunks vào SQLite.
    - Tạo embedding và upsert vào Qdrant.
    - Cập nhật trạng thái index.
    """

    path = Path(file_path).resolve()

    if not path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file: {path}"
        )

    if path.suffix.lower() != ".pdf":
        raise ValueError("File phải có định dạng PDF.")

    file_hash = calculate_file_hash(path)

    # Kiểm tra tài liệu đã tồn tại chưa
    existing = get_document_by_hash(file_hash)

    if existing and existing["index_status"] == "indexed":
        return {
            "filename": path.name,
            "document_id": existing["id"],
            "status": "skipped",
            "message": "Tài liệu đã được lập chỉ mục trước đó."
        }

    if existing:
        # Khôi phục quá trình lập chỉ mục bị lỗi hoặc gián đoạn
        document_id = existing["id"]

        update_document_index_status(
            document_id,
            "pending"
        )

        chunks_for_qdrant = get_chunks_for_document(
            document_id
        )

        if not chunks_for_qdrant:
            raise ValueError(
                "Tài liệu đã tồn tại nhưng không có chunks. "
                "Cần kiểm tra dữ liệu SQLite."
            )

    else:
        # Xử lý PDF mới
        chunks = prepare_pdf_chunks(path)

        document_id, chunks_for_qdrant = (
            insert_document_with_chunks(
                filename=path.name,
                file_type="pdf",
                file_path=str(path),
                file_hash=file_hash,
                chunks=chunks,
            )
        )

    try:
        # Qdrant tự gọi Embedding Engine bên trong
        vector_store = get_qdrant_store()

        vector_count = vector_store.upsert_chunks(
            chunks_for_qdrant,
            batch_size=8
        )

        update_document_index_status(
            document_id,
            "indexed"
        )

        return {
            "filename": path.name,
            "document_id": document_id,
            "chunk_count": len(chunks_for_qdrant),
            "vector_count": vector_count,
            "status": "indexed",
            "message": "Lập chỉ mục thành công."
        }

    except Exception as error:
        update_document_index_status(
            document_id,
            "failed",
            error_message=str(error)
        )

        raise


def ingest_pdf_folder(folder_path):
    """
    Nhập lần lượt tất cả PDF trong một thư mục.
    Một file lỗi không làm dừng các file còn lại.
    """

    folder = Path(folder_path)

    if not folder.exists() or not folder.is_dir():
        raise NotADirectoryError(
            f"Không tìm thấy thư mục: {folder}"
        )

    initialize_database()

    pdf_files = sorted(folder.rglob("*.pdf"))

    results = []

    print(f"Tìm thấy {len(pdf_files)} file PDF.")

    for index, pdf_path in enumerate(pdf_files, start=1):
        print(
            f"\n[{index}/{len(pdf_files)}] "
            f"Đang xử lý: {pdf_path.name}"
        )

        try:
            result = ingest_pdf(pdf_path)

            results.append(result)

            print(
                f"Trạng thái: {result['status']} | "
                f"Chunks: {result.get('chunk_count', 0)} | "
                f"Vectors: {result.get('vector_count', 0)}"
            )

        except Exception as error:
            error_result = {
                "filename": pdf_path.name,
                "status": "failed",
                "message": str(error),
            }

            results.append(error_result)

            print(f"LỖI: {error}")

    successful = sum(
        1 for item in results
        if item["status"] == "indexed"
    )

    skipped = sum(
        1 for item in results
        if item["status"] == "skipped"
    )

    failed = sum(
        1 for item in results
        if item["status"] == "failed"
    )

    print("\n========== KẾT QUẢ ==========")
    print(f"Tổng số PDF: {len(pdf_files)}")
    print(f"Thành công: {successful}")
    print(f"Đã tồn tại, bỏ qua: {skipped}")
    print(f"Thất bại: {failed}")

    return results
