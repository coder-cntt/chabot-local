
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


EMPTY_VALUES = {
    "",
    "-",
    "--",
    "—",
    "n/a",
    "na",
    "null",
    "none",
}


TRUE_VALUES = {
    "1",
    "true",
    "yes",
    "y",
    "co",
    "có",
    "da",
    "đã",
    "hoan thanh",
    "hoàn thành",
}


FALSE_VALUES = {
    "0",
    "false",
    "no",
    "n",
    "khong",
    "không",
    "chua",
    "chưa",
    "khong hoan thanh",
    "không hoàn thành",
}


def _is_empty(value):
    if value is None:
        return True

    if isinstance(value, str):
        return value.strip().lower() in EMPTY_VALUES

    return False


def normalize_text(value):
    if _is_empty(value):
        return None

    text = str(value)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _parse_decimal(value):
    """
    Hỗ trợ định dạng số Việt Nam:
    1.250       -> 1250
    1.250,50    -> 1250.50
    1250,50     -> 1250.50
    1250.50     -> 1250.50
    """

    if isinstance(value, bool):
        raise ValueError("Không chấp nhận boolean làm số.")

    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value))
        except InvalidOperation as error:
            raise ValueError("Giá trị số không hợp lệ.") from error

    text = str(value).strip()
    text = text.replace(" ", "").replace("\u00a0", "")

    if not text:
        raise ValueError("Giá trị số rỗng.")

    if not re.fullmatch(r"[+-]?[0-9.,]+", text):
        raise ValueError(f"Giá trị số không hợp lệ: {value}")

    if "," in text and "." in text:
        # Ví dụ: 1.234,56
        text = text.replace(".", "").replace(",", ".")

    elif "," in text:
        # Dấu phẩy là dấu thập phân theo quy ước Việt Nam.
        text = text.replace(",", ".")

    elif "." in text:
        # Các nhóm 3 chữ số sau dấu chấm được xem là phân cách hàng nghìn.
        unsigned = text.lstrip("+-")
        parts = unsigned.split(".")

        if (
            len(parts) > 1
            and all(len(part) == 3 for part in parts[1:])
        ):
            text = text.replace(".", "")

    try:
        return Decimal(text)
    except InvalidOperation as error:
        raise ValueError(
            f"Không thể chuyển thành số: {value}"
        ) from error


def normalize_number(value):
    if _is_empty(value):
        return None

    number = _parse_decimal(value)
    return float(number)


def normalize_integer(value):
    if _is_empty(value):
        return None

    number = _parse_decimal(value)

    if number != number.to_integral_value():
        raise ValueError(
            f"Giá trị không phải số nguyên: {value}"
        )

    return int(number)


def normalize_date(value):
    if _is_empty(value):
        return None

    if isinstance(value, datetime):
        return value.date().isoformat()

    if isinstance(value, date):
        return value.isoformat()

    text = str(value).strip()

    formats = (
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%Y-%m-%d",
    )

    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue

    raise ValueError(f"Ngày tháng không hợp lệ: {value}")


def normalize_datetime(value):
    if _is_empty(value):
        return None

    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")

    text = str(value).strip()

    formats = (
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
    )

    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).isoformat(sep=" ")
        except ValueError:
            continue

    try:
        parsed = datetime.fromisoformat(text)
        return parsed.isoformat(sep=" ", timespec="seconds")
    except ValueError as error:
        raise ValueError(
            f"Thời gian không hợp lệ: {value}"
        ) from error


def normalize_boolean(value):
    if _is_empty(value):
        return None

    text = str(value).strip().lower()

    if text in TRUE_VALUES:
        return True

    if text in FALSE_VALUES:
        return False

    raise ValueError(f"Giá trị boolean không hợp lệ: {value}")


NORMALIZERS = {
    "text": normalize_text,
    "number": normalize_number,
    "integer": normalize_integer,
    "date": normalize_date,
    "datetime": normalize_datetime,
    "boolean": normalize_boolean,
}


def normalize_row(row, approved_mappings):
    """
    Chuyển một dòng dữ liệu nguồn thành dữ liệu chuẩn.

    Chỉ nhận mapping đã approved.
    Mapping có canonical_key trùng nhau sẽ bị từ chối.

    Kết quả:
    {
        "data": {...},
        "errors": [...],
        "status": "valid" hoặc "invalid"
    }
    """

    if not isinstance(row, (list, tuple)):
        raise ValueError("row phải là list hoặc tuple.")

    if not isinstance(approved_mappings, list):
        raise ValueError(
            "approved_mappings phải là list."
        )

    normalized_data = {}
    errors = []
    used_keys = set()

    for mapping in approved_mappings:
        if mapping.get("status") != "approved":
            continue

        column_index = mapping.get("source_column_index")
        canonical_key = mapping.get("canonical_key")
        data_type = mapping.get("data_type")

        if (
            not isinstance(column_index, int)
            or isinstance(column_index, bool)
            or column_index < 0
        ):
            raise ValueError("source_column_index không hợp lệ.")

        if not canonical_key:
            raise ValueError("Mapping thiếu canonical_key.")

        if canonical_key in used_keys:
            raise ValueError(
                f"Trùng canonical_key: {canonical_key}"
            )

        if data_type not in NORMALIZERS:
            raise ValueError(
                f"data_type không được hỗ trợ: {data_type}"
            )

        used_keys.add(canonical_key)

        raw_value = (
            row[column_index]
            if column_index < len(row)
            else None
        )

        try:
            normalized_data[canonical_key] = (
                NORMALIZERS[data_type](raw_value)
            )

        except (ValueError, TypeError) as error:
            normalized_data[canonical_key] = None

            errors.append({
                "source_column_index": column_index,
                "source_column_name": mapping.get(
                    "source_column_name"
                ),
                "canonical_key": canonical_key,
                "raw_value": str(raw_value),
                "error": str(error),
            })

    return {
        "data": normalized_data,
        "errors": errors,
        "status": "invalid" if errors else "valid",
    }
