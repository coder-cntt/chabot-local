
from app.hybrid_search import hybrid_search


def retrieve(
    query,
    top_k=5,
    max_context_chars=12000,
):
    """
    Nhận câu hỏi và trả về:
    - Các đoạn tài liệu liên quan
    - Danh sách nguồn
    - Context để chuyển sang RAG Generation
    """

    if not query or not query.strip():
        raise ValueError("Vui lòng nhập câu hỏi.")

    if top_k <= 0:
        raise ValueError("top_k phải lớn hơn 0.")

    results = hybrid_search(
        query=query,
        top_k=top_k,
    )

    context_parts = []
    sources = []
    used_chars = 0

    for index, item in enumerate(results, start=1):
        content = item["content"].strip()

        if not content:
            continue

        filename = item.get("filename") or "Không rõ tên file"
        page_number = item.get("page_number")

        source_label = (
            f"[Nguồn {index}] {filename}"
            f" - Trang {page_number}"
            if page_number is not None
            else f"[Nguồn {index}] {filename}"
        )

        remaining = max_context_chars - used_chars

        if remaining <= 0:
            break

        # Không vượt quá giới hạn context
        content = content[:remaining]

        context_parts.append(
            f"{source_label}\n{content}"
        )

        used_chars += len(content)

        sources.append({
            "source_number": index,
            "chunk_id": item["chunk_id"],
            "document_id": item["document_id"],
            "filename": filename,
            "page_number": page_number,
            "retrieval_score": item["retrieval_score"],
            "vector_rank": item["vector_rank"],
            "keyword_rank": item["keyword_rank"],
            "content": content,
            "cosine_score": item.get("cosine_score"),
            "keyword_rank_score": item.get("keyword_rank_score"),
            "retrieval_methods": item.get("retrieval_methods", [])
        })

    return {
        "query": query,
        "result_count": len(sources),
        "sources": sources,
        "context": "\n\n".join(context_parts),
    }


def print_retrieval_result(result):
    """In kết quả tìm kiếm để kiểm thử."""

    print("\n========== RETRIEVAL RESULT ==========")

    print(f"Câu hỏi: {result['query']}")
    print(f"Số kết quả: {result['result_count']}")

    for source in result["sources"]:
        print("\n------------------------------------")
        print(
            f"Nguồn: {source['filename']} "
            f"| Trang: {source['page_number']}"
        )
        print(f"Chunk ID: {source['chunk_id']}")
        print(
            f"RRF Score: "
            f"{source['retrieval_score']:.6f}"
        )
        print(
            f"Cosine score: {source['cosine_score']}"
        )

        print(
            f"Keyword BM25: {source['keyword_rank_score']}"
        )

        print(
            f"Retrieval methods: {source['retrieval_methods']}"
        )
        print(
            f"Vector rank: {source['vector_rank']} "
            f"| Keyword rank: {source['keyword_rank']}"
        )
        print("Nội dung:")
        print(source["content"])

    print("\n========== CONTEXT FOR LLM ==========")
    print(result["context"])
