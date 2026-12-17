import re
from typing import Any


def normalize_cell(value: Any) -> str | None:
    """
    Chuẩn hóa nội dung một ô trong bảng.
    Không tự thay đổi ý nghĩa dữ liệu.
    """

    if value is None:
        return None

    text = str(value)

    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = text.strip()

    return text if text else None


def normalize_table(
    raw_rows: list[list[Any]]
) -> dict:
    """
    Chuẩn hóa bảng thành headers và rows.

    Bảng có số cột khác nhau vẫn được giữ nguyên.
    """

    if not raw_rows:
        return {
            "headers": [],
            "rows": [],
            "column_count": 0,
            "row_count": 0,
        }

    normalized_rows = [
        [normalize_cell(cell) for cell in row]
        for row in raw_rows
    ]

    column_count = max(
        (len(row) for row in normalized_rows),
        default=0,
    )

    normalized_rows = [
        row + [None] * (column_count - len(row))
        for row in normalized_rows
    ]

    headers = normalized_rows[0]

    # Tạo tên cột mặc định nếu ô tiêu đề trống.
    normalized_headers = []

    for index, header in enumerate(headers):
        normalized_headers.append(
            header or f"column_{index + 1}"
        )

    data_rows = normalized_rows[1:]

    return {
        "headers": normalized_headers,
        "rows": data_rows,
        "column_count": column_count,
        "row_count": len(data_rows),
    }