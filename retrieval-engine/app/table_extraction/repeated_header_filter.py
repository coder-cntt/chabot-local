
import re
from collections import defaultdict
from typing import Any


def _normalize_text(value: Any) -> str:
    """Chuẩn hóa nội dung để so sánh giữa các trang."""
    if value is None:
        return ""

    text = str(value).lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _table_content_signature(table: dict) -> tuple:
    """Tạo chữ ký nội dung của bảng."""
    headers = tuple(
        _normalize_text(value)
        for value in table.get("headers", [])
    )

    rows = tuple(
        tuple(_normalize_text(value) for value in row)
        for row in table.get("raw_rows", [])
    )

    return headers, rows


def _table_position_signature(
    bbox: list,
    page_width: float,
    page_height: float,
) -> tuple:
    """So sánh vị trí tương đối của bảng giữa các trang."""
    x0, y0, x1, y1 = bbox

    return (
        round(x0 / page_width, 2),
        round(y0 / page_height, 2),
        round(x1 / page_width, 2),
        round(y1 / page_height, 2),
    )


def filter_repeated_page_headers(
    tables: list[dict],
) -> list[dict]:
    """
    Loại các bảng có nội dung và vị trí lặp lại
    ở vùng đầu trang của cùng một tài liệu.

    Chỉ loại khi có ít nhất hai trang khác nhau
    cùng chứa bảng tương ứng.
    """
    groups = defaultdict(set)

    for table in tables:
        page_height = table.get("page_height")
        page_width = table.get("page_width")
        bbox = table.get("bbox")

        if not page_height or not page_width or not bbox:
            continue

        # Chỉ xét vùng đầu trang.
        if bbox[3] > page_height * 0.22:
            continue

        content_signature = _table_content_signature(table)

        if not any(
            value
            for row in content_signature[1]
            for value in row
        ):
            continue

        position_signature = _table_position_signature(
            bbox,
            page_width,
            page_height,
        )

        key = (content_signature, position_signature)

        groups[key].add(table["page_number"])

    repeated_keys = {
        key
        for key, pages in groups.items()
        if len(pages) >= 2
    }

    filtered_tables = []

    for table in tables:
        page_height = table.get("page_height")
        page_width = table.get("page_width")
        bbox = table.get("bbox")

        if not page_height or not page_width or not bbox:
            filtered_tables.append(table)
            continue

        if bbox[3] > page_height * 0.22:
            filtered_tables.append(table)
            continue

        key = (
            _table_content_signature(table),
            _table_position_signature(
                bbox,
                page_width,
                page_height,
            ),
        )

        if key not in repeated_keys:
            filtered_tables.append(table)

    return filtered_tables
