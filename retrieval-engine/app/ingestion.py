
import hashlib
from pathlib import Path
from app.table_extraction.table_extractor import (
    extract_tables_from_pdf,
)

from app.table_extraction.table_storage import (
    save_extracted_tables,
)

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

class NoExtractableTextError(ValueError):
    """PDF không có nội dung văn bản có thể trích xuất."""

    def __init__(self, message, pages_without_text=None):
        super().__init__(message)
        self.pages_without_text = pages_without_text or []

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



def prepare_pdf_chunks_with_report(file_path):
    """
    PDF -> Text -> Clean -> Chunks.

    Không sử dụng OCR.

    Trả về:
        chunks: Danh sách chunks hợp lệ.
        pages_without_text: Các trang không trích xuất được text.
    """

    pages = extract_pdf(str(file_path))

    cleaned_pages = []
    pages_without_text = []

    for page in pages:

        cleaned_text = clean_text(page["text"])

        if cleaned_text:
            cleaned_pages.append({
                "page_number": page["page_number"],
                "text": cleaned_text,
            })
        else:
            pages_without_text.append(
                page["page_number"]
            )

    if not cleaned_pages:
        raise NoExtractableTextError(
            "Không tìm thấy nội dung văn bản có thể trích xuất. "
            "PDF có thể là tài liệu scan hoặc dạng hình ảnh.",
            pages_without_text=pages_without_text,
        )

    chunks = chunk_pages(cleaned_pages)

    if not chunks:
        raise ValueError(
            "Không tạo được chunks từ tài liệu PDF."
        )

    return chunks, pages_without_text


def prepare_pdf_chunks(file_path):
    """
    Giữ tương thích với những nơi đang gọi hàm cũ.
    """

    chunks, _ = prepare_pdf_chunks_with_report(file_path)

    return chunks

def ingest_pdf(file_path):
    """
    Tiếp nhận một PDF.

    - Kiểm tra file trùng bằng SHA256.
    - Lưu document và chunks vào SQLite.
    - Trích xuất bảng và lưu vào SQLite.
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
    existing = get_document_by_hash(file_hash)

    if existing and existing["index_status"] == "indexed":
        return {
            "filename": path.name,
            "document_id": existing["id"],
            "status": "skipped",
            "message": "Tài liệu đã được lập chỉ mục trước đó."
        }

    pages_without_text = []

    if existing:
        document_id = existing["id"]
        chunks_for_qdrant = None

    else:
        # PDF mới: phải có text trước khi tạo document.
        chunks, pages_without_text = (
            prepare_pdf_chunks_with_report(path)
        )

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
        # Từ đây, mọi lỗi xử lý tài liệu đã có document_id
        # đều phải chuyển trạng thái sang failed.
        update_document_index_status(
            document_id,
            "pending"
        )

        if existing:
            # Khôi phục tài liệu đã tồn tại nhưng chưa indexed.
            chunks_for_qdrant = get_chunks_for_document(
                document_id
            )

            if not chunks_for_qdrant:
                raise ValueError(
                    "Tài liệu đã tồn tại nhưng không có chunks. "
                    "Cần kiểm tra dữ liệu SQLite."
                )

        # Trích xuất bảng bên trong try để bắt được lỗi.
        extracted_tables = extract_tables_from_pdf(
            str(path)
        )

        saved_table_count = save_extracted_tables(
            document_id,
            extracted_tables,
        )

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
            "pages_without_text": pages_without_text,
            "message": "Lập chỉ mục thành công.",
            "table_count": saved_table_count
        }

    except Exception as error:
        update_document_index_status(
            document_id,
            "failed",
            error_message=str(error)
        )
        raise

    except NoExtractableTextError:
        # PDF mới không có nội dung text:
        # không tạo document rỗng và không gọi OCR.
        raise

    except Exception as error:
        if document_id is not None:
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

        except NoExtractableTextError as error:
            error_result = {
                "filename": pdf_path.name,
                "status": "no_text",
                "pages_without_text": error.pages_without_text,
                "message": (
                    "Không có nội dung text để lập chỉ mục. "
                    "Tài liệu được bỏ qua vì hệ thống không sử dụng OCR."
                ),
            }

            results.append(error_result)

            print(
                "BỎ QUA: Không có text để lập chỉ mục. "
                f"Trang: {error.pages_without_text}"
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

    no_text = sum(
        1 for item in results
        if item["status"] == "no_text"
    )

    failed = sum(
        1 for item in results
        if item["status"] == "failed"
    )

    print("\n========== KẾT QUẢ ==========")
    print(f"Tổng số PDF: {len(pdf_files)}")
    print(f"Thành công: {successful}")
    print(f"Đã tồn tại, bỏ qua: {skipped}")
    print(f"Không có text: {no_text}")
    print(f"Thất bại: {failed}")

    return results
