
import logging
from typing import Any

logger = logging.getLogger(__name__)


def _get_bbox_key(table: Any) -> tuple[float, ...]:
    """
    Tạo khóa nhận diện bảng dựa trên tọa độ bbox.
    Làm tròn để hạn chế sai lệch số thực.
    """
    return tuple(round(float(value), 1) for value in table.bbox)


def detect_tables(page: Any) -> list[Any]:
    """
    Phát hiện bảng trên một trang PDF.

    Ưu tiên:
    1. Bảng có đường kẻ.
    2. Bảng không có đường kẻ.

    Không sử dụng OCR.
    """

    if not hasattr(page, "find_tables"):
        raise RuntimeError(
            "PyMuPDF hiện tại không hỗ trợ find_tables(). "
            "Vui lòng kiểm tra phiên bản PyMuPDF."
        )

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

    detected_tables = []
    seen_bboxes = set()
    errors = []

    for strategy in strategies:
        try:
            result = page.find_tables(**strategy)

            for table in getattr(result, "tables", []):
                bbox_key = _get_bbox_key(table)

                if bbox_key in seen_bboxes:
                    continue

                seen_bboxes.add(bbox_key)
                detected_tables.append(table)

        except Exception as error:
            errors.append(error)
            logger.warning(
                "Không thể phát hiện bảng với chiến lược %s: %s",
                strategy,
                error,
            )

    if errors and not detected_tables:
        raise RuntimeError(
            "Không thể phát hiện bảng bằng các chiến lược hiện có."
        ) from errors[-1]

    return detected_tables
