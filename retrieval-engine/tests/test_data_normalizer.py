
import pytest

from app.table_extraction.data_normalizer import (
    normalize_text,
    normalize_number,
    normalize_integer,
    normalize_date,
    normalize_datetime,
    normalize_boolean,
    normalize_row,
)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("  Phòng   A  ", "Phòng A"),
        ("Đơn vị thực hiện", "Đơn vị thực hiện"),
        ("", None),
        (" - ", None),
        (None, None),
    ],
)
def test_normalize_text(value, expected):
    assert normalize_text(value) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        ("1.250", 1250.0),
        ("1.250,50", 1250.5),
        ("1250,50", 1250.5),
        ("1250.50", 1250.5),
        ("-250", -250.0),
    ],
)
def test_normalize_number(value, expected):
    assert normalize_number(value) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        ("1.250", 1250),
        ("1250", 1250),
        ("-250", -250),
    ],
)
def test_normalize_integer(value, expected):
    assert normalize_integer(value) == expected


def test_integer_rejects_decimal():
    with pytest.raises(ValueError):
        normalize_integer("12,5")


@pytest.mark.parametrize(
    "value,expected",
    [
        ("18/12/2026", "2026-12-18"),
        ("18-12-2026", "2026-12-18"),
        ("18.12.2026", "2026-12-18"),
        ("2026-12-18", "2026-12-18"),
    ],
)
def test_normalize_date(value, expected):
    assert normalize_date(value) == expected


def test_normalize_datetime():
    assert normalize_datetime(
        "18/12/2026 08:30:45"
    ) == "2026-12-18 08:30:45"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("Có", True),
        ("Đã", True),
        ("Yes", True),
        ("1", True),
        ("Không", False),
        ("Chưa", False),
        ("No", False),
        ("0", False),
    ],
)
def test_normalize_boolean(value, expected):
    assert normalize_boolean(value) is expected


def test_normalize_row_with_approved_mappings():
    mappings = [
        {
            "source_column_index": 0,
            "source_column_name": "Đơn vị",
            "canonical_key": "implementing_unit",
            "data_type": "text",
            "status": "approved",
        },
        {
            "source_column_index": 1,
            "source_column_name": "Số văn bản",
            "canonical_key": "document_count",
            "data_type": "integer",
            "status": "approved",
        },
        {
            "source_column_index": 2,
            "source_column_name": "Ngày báo cáo",
            "canonical_key": "report_date",
            "data_type": "date",
            "status": "approved",
        },
    ]

    result = normalize_row(
        [
            " Phòng A ",
            "1.250",
            "18/12/2026",
        ],
        mappings,
    )

    assert result["status"] == "valid"
    assert result["data"] == {
        "implementing_unit": "Phòng A",
        "document_count": 1250,
        "report_date": "2026-12-18",
    }
    assert result["errors"] == []


def test_suggested_mapping_is_not_used():
    mappings = [
        {
            "source_column_index": 0,
            "canonical_key": "document_count",
            "data_type": "integer",
            "status": "suggested",
        }
    ]

    result = normalize_row(["100"], mappings)

    assert result["status"] == "valid"
    assert result["data"] == {}


def test_invalid_value_is_recorded():
    mappings = [
        {
            "source_column_index": 0,
            "source_column_name": "Số văn bản",
            "canonical_key": "document_count",
            "data_type": "integer",
            "status": "approved",
        }
    ]

    result = normalize_row(
        ["một trăm"],
        mappings,
    )

    assert result["status"] == "invalid"
    assert result["data"]["document_count"] is None
    assert len(result["errors"]) == 1


def test_duplicate_canonical_key_is_rejected():
    mappings = [
        {
            "source_column_index": 0,
            "canonical_key": "document_count",
            "data_type": "integer",
            "status": "approved",
        },
        {
            "source_column_index": 1,
            "canonical_key": "document_count",
            "data_type": "integer",
            "status": "approved",
        },
    ]

    with pytest.raises(ValueError):
        normalize_row(["10", "20"], mappings)


def test_invalid_mapping_status_is_ignored():
    mappings = [
        {
            "source_column_index": 0,
            "canonical_key": "document_count",
            "data_type": "integer",
            "status": "rejected",
        }
    ]

    result = normalize_row(["100"], mappings)

    assert result["data"] == {}
