import sys
from pathlib import Path
from app.ingestion import ingest_pdf, NoExtractableTextError

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from app.config import PDF_INBOX_DIR
from app.db import initialize_database
from app.ingestion import ingest_pdf


def main():
    print("=" * 60)
    print("OFFLINE RAG - BATCH PDF INGESTION")
    print("=" * 60)

    initialize_database()

    pdf_files = sorted(PDF_INBOX_DIR.glob("*.pdf"))

    if not pdf_files:
        print("Không tìm thấy PDF trong thư mục inbox.")
        print(f"Thư mục: {PDF_INBOX_DIR}")
        return

    print(f"Tìm thấy {len(pdf_files)} PDF.\n")

    success = 0
    skipped = 0
    failed = 0
    no_text = 0

    for index, pdf_path in enumerate(pdf_files, start=1):
        print("-" * 60)
        print(f"[{index}/{len(pdf_files)}] {pdf_path.name}")

        try:
            result = ingest_pdf(str(pdf_path))

            print(f"Trạng thái: {result['status']}")
            print(f"Document ID: {result.get('document_id', 'N/A')}")
            print(result["message"])

            if result["status"] == "indexed":
                print(
                    f"Số Chunk: {result.get('chunk_count', 0)}"
                )
                print(
                    f"Số Vector: {result.get('vector_count', 0)}"
                )
                success += 1

            elif result["status"] == "skipped":
                skipped += 1

        except NoExtractableTextError as error:
                    print("BỎ QUA: PDF không có text, không sử dụng OCR.")
                    print(f"Trang không có text: {error.pages_without_text}")
                    no_text += 1

        except Exception as error:
            print(f"LỖI: {error}")
            failed += 1

    print("\n" + "=" * 60)
    print("KẾT QUẢ NHẬP TÀI LIỆU")
    print("=" * 60)
    print(f"Tổng số PDF: {len(pdf_files)}")
    print(f"Nhập thành công: {success}")
    print(f"Đã tồn tại, bỏ qua: {skipped}")
    print(f"Thất bại: {failed}")
    print(f"PDF không có text: {no_text}")


if __name__ == "__main__":
    main()
