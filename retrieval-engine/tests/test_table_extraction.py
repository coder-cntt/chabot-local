import pytest

from app.table_extraction.table_normalizer import (
    normalize_table,
)


def test_normalize_table_with_different_column_count():

    raw_rows = [
        ["Đơn vị", "Tiếp nhận", "Đã xử lý"],
        ["A", "100", "80"],
        ["B", "120"],
    ]

    result = normalize_table(raw_rows)

    assert result["column_count"] == 3

    assert result["row_count"] == 2

    assert result["headers"] == [
        "Đơn vị",
        "Tiếp nhận",
        "Đã xử lý",
    ]

    assert result["rows"][1] == [
        "B",
        "120",
        None,
    ]


def test_normalize_empty_table():

    result = normalize_table([])

    assert result["headers"] == []

    assert result["rows"] == []

    assert result["column_count"] == 0


def test_normalize_empty_header():

    raw_rows = [
        ["Đơn vị", None, "Tồn đọng"],
        ["A", "100", "20"],
    ]

    result = normalize_table(raw_rows)

    assert result["headers"] == [
        "Đơn vị",
        "column_2",
        "Tồn đọng",
    ]


def test_normalize_multi_row_headers():
    raw_rows = [
        ["Đơn vị", "Kết quả", None, None],
        [None, "Tiếp nhận", "Đã xử lý", "Tồn đọng"],
        ["A", "100", "80", "20"],
    ]

    result = normalize_table(
        raw_rows,
        header_row_count=2,
        fill_merged_headers=True,
    )

    assert result["headers"] == [
        "Đơn vị",
        "Kết quả / Tiếp nhận",
        "Kết quả / Đã xử lý",
        "Kết quả / Tồn đọng",
    ]

    assert result["row_count"] == 1
    assert result["rows"][0] == ["A", "100", "80", "20"]


def test_normalize_table_without_header():
    raw_rows = [
        ["A", "100", "80"],
        ["B", "120", "100"],
    ]

    result = normalize_table(
        raw_rows,
        header_row_count=0,
    )

    assert result["headers"] == [
        "column_1",
        "column_2",
        "column_3",
    ]

    assert result["rows"] == raw_rows
    assert result["row_count"] == 2


def test_normalize_merged_header_cells():
    raw_rows = [
        ["Thông tin", None, "Kết quả"],
        ["Mã", "Tên đơn vị", "Số lượng"],
        ["A01", "Đơn vị A", "100"],
    ]

    result = normalize_table(
        raw_rows,
        header_row_count=2,
        fill_merged_headers=True,
    )

    assert result["headers"] == [
        "Thông tin / Mã",
        "Thông tin / Tên đơn vị",
        "Kết quả / Số lượng",
    ]


def test_normalize_preserves_raw_rows():
    raw_rows = [
        ["Kết quả", None],
        ["100", "200"],
    ]

    result = normalize_table(
        raw_rows,
        header_row_count=1,
        fill_merged_headers=True,
    )

    assert result["raw_rows"] == [
        ["Kết quả", None],
        ["100", "200"],
    ]


def test_normalize_invalid_header_count():
    import pytest

    with pytest.raises(ValueError):
        normalize_table(
            [["A", "B"]],
            header_row_count=2,
        )
