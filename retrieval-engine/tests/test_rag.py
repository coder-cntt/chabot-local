
from app.rag_service import ask_rag


def main():
    print("======================================")
    print("OFFLINE RAG - QUESTION ANSWERING TEST")
    print("======================================")

    while True:
        query = input(
            "\nNhập câu hỏi (gõ exit để thoát): "
        ).strip()

        if query.lower() == "exit":
            break

        if not query:
            print("Vui lòng nhập câu hỏi.")
            continue

        try:
            result = ask_rag(query)

            print("\n========== ANSWER ==========")
            print(result["answer"])

            print("\n========== SOURCES ==========")

            if not result["sources"]:
                print("Không có nguồn tài liệu.")
            else:
                print("\n===== TÀI LIỆU PDF ĐƯỢC SỬ DỤNG =====")

                for index, document in enumerate(result.get("documents", []), start=1):
                    print(f"\n[{index}] {document['filename']}")
                    print(f"    Document ID: {document['document_id']}")
                    print(f"    Loại file: {document['file_type']}")
                
                print("\n===== CHI TIẾT NGUỒN THAM KHẢO =====")

                for source in result.get("sources", []):
                    print(f"\n[Nguồn {source['source_number']}]")
                    print(f"File PDF: {source['filename']}")
                    print(f"Trang: {source['page_number']}")
                    print(f"Chunk ID: {source['chunk_id']}")
                    print(f"Nội dung: {source['content']}")

            print("\n========== STATUS ==========")
            print("Status:", result["status"])
            print(
                "Retrieved chunks:",
                result["retrieval_count"]
            )

        except Exception as error:
            print("\nĐÃ XẢY RA LỖI:")
            print(type(error).__name__, error)


if __name__ == "__main__":
    main()
