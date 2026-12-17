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