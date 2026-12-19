
import json
import sys
from pathlib import Path

# Cho phép chạy trực tiếp bằng:
# python tests/run_rag_evaluation.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.rag_service import ask_rag


DATASET_PATH = (
    PROJECT_ROOT
    / "tests"
    / "data"
    / "rag_evaluation.json"
)


def load_cases():
    if not DATASET_PATH.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy dataset: {DATASET_PATH}"
        )

    with open(
        DATASET_PATH,
        "r",
        encoding="utf-8-sig",
    ) as file:
        cases = json.load(file)

    if not isinstance(cases, list) or not cases:
        raise ValueError(
            "Dataset phải là danh sách và có ít nhất một câu hỏi."
        )

    return cases


def evaluate_case(case):
    query = case["query"]
    result = ask_rag(
        query=query,
        top_k=case.get("top_k", 5),
    )

    answer = result["answer"]
    sources = result["sources"]

    expected_keywords = case.get(
        "expected_keywords", []
    )

    expected_sources = case.get(
        "expected_sources", []
    )

    min_keyword_hits = case.get(
        "min_keyword_hits", 0
    )

    expect_no_context = case.get(
        "expect_no_context", False
    )

    answer_normalized = answer.casefold()

    matched_keywords = [
        keyword
        for keyword in expected_keywords
        if keyword.casefold() in answer_normalized
    ]

    actual_sources = {
        source.get("filename", "").casefold()
        for source in sources
    }

    missing_sources = [
        filename
        for filename in expected_sources
        if filename.casefold() not in actual_sources
    ]

    if expect_no_context:
        context_ok = (
            result["status"] == "no_context"
            and not sources
        )
    else:
        context_ok = (
            result["status"] == "success"
            and bool(sources)
        )

    keyword_ok = (
        len(matched_keywords) >= min_keyword_hits
    )

    source_ok = not missing_sources

    passed = (
        context_ok
        and keyword_ok
        and source_ok
    )

    return {
        "id": case.get("id", "UNKNOWN"),
        "passed": passed,
        "status": result["status"],
        "context_ok": context_ok,
        "keyword_ok": keyword_ok,
        "source_ok": source_ok,
        "matched_keywords": matched_keywords,
        "missing_sources": missing_sources,
        "answer": answer,
        "sources": [
            {
                "filename": source.get("filename"),
                "page_number": source.get("page_number"),

                # Điểm kết hợp RRF
                "retrieval_score": source.get(
                    "retrieval_score"
                ),

                # Điểm riêng của từng phương pháp
                "cosine_score": source.get(
                    "cosine_score"
                ),
                "keyword_rank_score": source.get(
                    "keyword_rank_score"
                ),

                # Thứ hạng và phương pháp truy xuất
                "vector_rank": source.get("vector_rank"),
                "keyword_rank": source.get("keyword_rank"),
                "retrieval_methods": source.get(
                    "retrieval_methods",
                    [],
                ),
            }
            for source in sources
        ],
    }


def main():
    cases = load_cases()

    total = len(cases)
    passed = 0
    failed = 0

    print("=" * 65)
    print("OFFLINE RAG - QUALITY EVALUATION")
    print("=" * 65)

    for index, case in enumerate(cases, start=1):
        print(
            f"\n[{index}/{total}] "
            f"{case.get('id', 'UNKNOWN')}"
        )
        print("Question:", case["query"])

        try:
            result = evaluate_case(case)

            if result["passed"]:
                passed += 1
                print("Result: PASS")
            else:
                failed += 1
                print("Result: FAIL")

            print("Status:", result["status"])
            print("Context check:", result["context_ok"])
            print("Keyword check:", result["keyword_ok"])
            print("Source check:", result["source_ok"])

            print("Matched keywords:")
            print(result["matched_keywords"])

            print("Missing sources:")
            print(result["missing_sources"])

            print("\nAnswer:")
            print(result["answer"])

            print("\nRetrieved sources:")

            for source in result["sources"]:
                print(
                    f"- {source['filename']} "
                    f"| Page: {source['page_number']}"
                )

                print(
                    f"  RRF: {source['retrieval_score']}"
                )

                print(
                    f"  Cosine: {source['cosine_score']}"
                )

                print(
                    f"  BM25: {source['keyword_rank_score']}"
                )

                print(
                    f"  Vector rank: {source['vector_rank']}"
                    f" | Keyword rank: {source['keyword_rank']}"
                )

                print(
                    f"  Methods: {source['retrieval_methods']}"
                )

        except Exception as error:
            failed += 1
            print("Result: ERROR")
            print(type(error).__name__, error)

    print("\n" + "=" * 65)
    print("EVALUATION SUMMARY")
    print("=" * 65)
    print("Total:", total)
    print("Passed:", passed)
    print("Failed:", failed)

    if total:
        print(
            f"Pass rate: {passed / total * 100:.2f}%"
        )


if __name__ == "__main__":
    main()
