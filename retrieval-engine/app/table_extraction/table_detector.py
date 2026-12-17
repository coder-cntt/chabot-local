from typing import Any


def detect_tables(page: Any) -> list[Any]:
    """
    Phát hiện các bảng trong một trang PDF.

    Ưu tiên:
    1. Bảng có đường kẻ.
    2. Bảng không có đường kẻ.

    Không sử dụng OCR.
    """

    if not hasattr(page, "find_tables"):
        raise RuntimeError(
            "Phiên bản PyMuPDF hiện tại không hỗ trợ find_tables(). "
            "Vui lòng kiểm tra và nâng cấp PyMuPDF."
        )

    detected_tables = []

    strategies = [
        {
            "vertical_strategy": "lines",
            "horizontal_strategy": "lines",
        },
        {
            "vertical_strategy": "text",
            "horizontal_strategy": "text",
            "min_words_vertical": 3,
            "min_words_horizontal": 1,
        },
    ]

    for strategy in strategies:
        try:
            result = page.find_tables(
                strategy=strategy
            )

            tables = getattr(result, "tables", [])

            for table in tables:
                if table not in detected_tables:
                    detected_tables.append(table)

        except Exception:
            continue

    return detected_tables