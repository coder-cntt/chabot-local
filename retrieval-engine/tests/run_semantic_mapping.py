
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db import initialize_database
from app.table_extraction.semantic_mapping_runner import (
    run_semantic_mapping_batch,
)


if __name__ == "__main__":
    initialize_database()

    result = run_semantic_mapping_batch(
        batch_size=10,
    )

    print("\n========== SEMANTIC MAPPING SUMMARY ==========")
    print(f"Đã xử lý: {result['processed']}")
    print(f"Hoàn thành: {result['completed']}")
    print(f"Thất bại: {result['failed']}")
    print(f"Bảng đã hoàn thành trước đó: {result['skipped']}")
    print(f"Tổng số cột: {result['total_columns']}")
    print(f"Nhận diện bằng Rule: {result['rule_mapped']}")
    print(f"Đề xuất bằng LLM: {result['llm_suggested']}")
    print(f"Chưa nhận diện: {result['unmapped_columns']}")

    if result["failed"]:
        raise SystemExit(1)
