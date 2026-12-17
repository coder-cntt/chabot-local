
import re
from typing import Any


def normalize_cell(value: Any) -> str | None:
    """Chuẩn hóa nội dung một ô, không thay đổi ý nghĩa dữ liệu."""
    if value is None:
        return None

    text = str(value)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = text.strip()

    return text if text else None


def _fill_header_cells(
    header_rows: list[list[str | None]],
) -> list[list[str | None]]:
    """
    Điền ô trống trong vùng tiêu đề.

    Hỗ trợ mô phỏng ô gộp theo chiều ngang và chiều dọc.
    Chỉ áp dụng cho vùng tiêu đề, không áp dụng cho dữ liệu.
    """
    rows = [row.copy() for row in header_rows]

    # Điền ngang: tiêu đề nhóm áp dụng cho các cột con.
    for row in rows:
        last_value = None

        for index, value in enumerate(row):
            if value is not None:
                last_value = value
            elif last_value is not None:
                row[index] = last_value

    # Điền dọc: tiêu đề kéo dài qua nhiều hàng.
    for row_index in range(1, len(rows)):
        for col_index in range(len(rows[row_index])):
            if (
                rows[row_index][col_index] is None
                and rows[row_index - 1][col_index] is not None
            ):
                rows[row_index][col_index] = (
                    rows[row_index - 1][col_index]
                )

    return rows


def normalize_table(
    raw_rows: list[list[Any]],
    header_row_count: int = 1,
    fill_merged_headers: bool = False,
) -> dict:
    """
    Chuẩn hóa bảng PDF.

    header_row_count:
        Số hàng tiêu đề.
        0 nghĩa là bảng không có tiêu đề.

    fill_merged_headers:
        Cho phép điền ô trống trong vùng tiêu đề
        để xử lý các ô gộp.

    Luôn giữ raw_rows đã chuẩn hóa để đối chiếu dữ liệu gốc.
    """

    if header_row_count < 0:
        raise ValueError("header_row_count không được âm.")

    if not raw_rows:
        return {
            "headers": [],
            "header_rows": [],
            "raw_rows": [],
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

    if header_row_count > len(normalized_rows):
        raise ValueError(
            "Số hàng tiêu đề lớn hơn số hàng thực tế."
        )

    header_rows = [
        row.copy()
        for row in normalized_rows[:header_row_count]
    ]

    if fill_merged_headers and header_rows:
        header_rows = _fill_header_cells(header_rows)

    headers = []

    for col_index in range(column_count):
        parts = []

        for row in header_rows:
            value = row[col_index]

            if value and value not in parts:
                parts.append(value)

        if parts:
            headers.append(" / ".join(parts))
        else:
            headers.append(f"column_{col_index + 1}")

    data_rows = normalized_rows[header_row_count:]

    return {
        "headers": headers,
        "header_rows": header_rows,
        "raw_rows": normalized_rows,
        "rows": data_rows,
        "column_count": column_count,
        "row_count": len(data_rows),
    }
