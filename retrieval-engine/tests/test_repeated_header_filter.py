
from app.table_extraction.repeated_header_filter import (
    filter_repeated_page_headers,
)


def make_table(
    page_number,
    headers,
    rows,
    bbox=None,
):
    return {
        "page_number": page_number,
        "page_width": 595,
        "page_height": 842,
        "bbox": bbox or [100, 40, 500, 100],
        "headers": headers,
        "raw_rows": rows,
    }


def test_removes_identical_repeated_header_on_multiple_pages():
    tables = [
        make_table(
            1,
            ["VIETTEL AI RACE", "TD021"],
            [["XỬ LÝ TIẾNG VIỆT", "Lần ban hành: 1"]],
        ),
        make_table(
            2,
            ["VIETTEL AI RACE", "TD021"],
            [["XỬ LÝ TIẾNG VIỆT", "Lần ban hành: 1"]],
        ),
    ]

    result = filter_repeated_page_headers(tables)

    assert result == []


def test_keeps_table_appearing_on_only_one_page():
    tables = [
        make_table(
            1,
            ["Đơn vị", "Số lượng"],
            [["Đơn vị A", "100"]],
        ),
    ]

    result = filter_repeated_page_headers(tables)

    assert len(result) == 1


def test_keeps_tables_with_different_content():
    tables = [
        make_table(
            1,
            ["Đơn vị", "Số lượng"],
            [["Đơn vị A", "100"]],
        ),
        make_table(
            2,
            ["Đơn vị", "Số lượng"],
            [["Đơn vị B", "200"]],
        ),
    ]

    result = filter_repeated_page_headers(tables)

    assert len(result) == 2


def test_keeps_repeated_tables_outside_header_area():
    bbox = [100, 300, 500, 400]

    tables = [
        make_table(
            1,
            ["Đơn vị", "Số lượng"],
            [["Đơn vị A", "100"]],
            bbox,
        ),
        make_table(
            2,
            ["Đơn vị", "Số lượng"],
            [["Đơn vị A", "100"]],
            bbox,
        ),
    ]

    result = filter_repeated_page_headers(tables)

    assert len(result) == 2


def test_keeps_tables_at_different_positions():
    tables = [
        make_table(
            1,
            ["Đơn vị", "Số lượng"],
            [["Đơn vị A", "100"]],
            [100, 40, 500, 100],
        ),
        make_table(
            2,
            ["Đơn vị", "Số lượng"],
            [["Đơn vị A", "100"]],
            [100, 150, 500, 210],
        ),
    ]

    result = filter_repeated_page_headers(tables)

    assert len(result) == 2
