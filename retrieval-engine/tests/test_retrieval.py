
from app.retrieval_service import (
    retrieve,
    print_retrieval_result,
)


def main():
    print("====================================")
    print("OFFLINE RAG - RETRIEVAL TEST")
    print("====================================")

    query = input(
        "\nNhập câu hỏi cần tìm kiếm: "
    ).strip()

    if not query:
        print("Câu hỏi không được để trống.")
        return

    try:
        result = retrieve(
            query=query,
            top_k=5,
        )

        print_retrieval_result(result)

        if result["result_count"] == 0:
            print(
                "\nKhông tìm thấy đoạn tài liệu phù hợp. "
                "Hãy kiểm tra tài liệu đã được lập chỉ mục chưa."
            )

    except Exception as error:
        print("\nĐÃ XẢY RA LỖI:")
        print(type(error).__name__, error)


if __name__ == "__main__":
    main()
