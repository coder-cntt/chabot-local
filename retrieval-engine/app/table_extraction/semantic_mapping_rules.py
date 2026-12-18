
import re
import unicodedata

from app.table_extraction.semantic_fields import (
    list_semantic_fields,
)


# Chỉ khai báo các alias có ý nghĩa đủ rõ ràng.
COLUMN_ALIASES = {
    "reporting_period": [
        "ky bao cao",
        "thoi ky bao cao",
    ],
    "report_date": [
        "ngay bao cao",
        "ngay lap bao cao",
    ],
    "implementation_date": [
        "ngay trien khai",
        "thoi gian trien khai",
        "thoi diem trien khai",
        "ngay thuc hien",
    ],
    "implementing_unit": [
        "don vi thuc hien",
        "don vi trien khai",
        "co quan thuc hien",
        "don vi chu tri thuc hien",
    ],
    "receiving_unit": [
        "don vi tiep nhan",
        "co quan tiep nhan",
    ],
    "task_name": [
        "ten nhiem vu",
        "noi dung nhiem vu",
        "ten cong viec",
    ],
    "document_count": [
        "tong so van ban",
        "so luong van ban",
        "tong so ho so",
    ],
    "processed_document_count": [
        "so van ban da xu ly",
        "so ho so da xu ly",
        "van ban da xu ly",
    ],
    "pending_document_count": [
        "so van ban chua xu ly",
        "so ho so chua xu ly",
        "van ban dang cho xu ly",
    ],
    "completed_document_count": [
        "so van ban hoan thanh",
        "so ho so hoan thanh",
    ],
    "implementation_result": [
        "ket qua thuc hien",
        "ket qua trien khai",
        "tinh hinh thuc hien",
    ],
    "notes": [
        "ghi chu",
        "ghi chu them",
    ],
}


def normalize_column_name(value):
    """
    Chuẩn hóa tên cột:
    - Bỏ dấu tiếng Việt.
    - Chuyển đ thành d.
    - Chuyển chữ thường.
    - Chuẩn hóa dấu câu và khoảng trắng.
    """

    if value is None:
        return ""

    text = str(value).strip().lower()
    text = text.replace("đ", "d")

    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        char
        for char in text
        if not unicodedata.combining(char)
    )

    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _build_alias_index():
    """
    Xây dựng index alias.
    Nếu một alias bị gán cho nhiều canonical_key,
    không cho phép sử dụng alias đó.
    """

    candidates = {}

    for canonical_key, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            normalized = normalize_column_name(alias)

            if normalized:
                candidates.setdefault(normalized, set()).add(
                    canonical_key
                )

    return {
        alias: next(iter(keys))
        for alias, keys in candidates.items()
        if len(keys) == 1
    }


def match_column_name(column_name, semantic_fields=None):
    """
    Trả về ánh xạ nếu tên cột khớp chính xác alias.

    Không tìm thấy hoặc trường chuẩn không tồn tại
    thì trả về None.
    """

    normalized = normalize_column_name(column_name)

    if not normalized:
        return None

    alias_index = _build_alias_index()
    canonical_key = alias_index.get(normalized)

    if canonical_key is None:
        return None

    if semantic_fields is None:
        semantic_fields = list_semantic_fields()

    available_fields = {
        field["canonical_key"]: field
        for field in semantic_fields
        if field.get("is_active", 1)
    }

    semantic_field = available_fields.get(canonical_key)

    if semantic_field is None:
        return None

    return {
        "source_column_name": str(column_name).strip(),
        "canonical_key": canonical_key,
        "semantic_field_id": semantic_field["id"],
        "confidence": 1.0,
        "mapping_method": "rule",
        "status": "approved",
        "evidence": {
            "normalized_source": normalized,
            "matched_alias": normalized,
            "rule_type": "exact_alias",
        },
    }


def map_table_columns(headers, semantic_fields=None):
    """
    Ánh xạ từng cột trong headers.

    Kết quả giữ nguyên thứ tự cột.
    Cột chưa nhận diện có mapping=None.
    """

    if not isinstance(headers, list):
        raise ValueError("headers phải là một danh sách.")

    results = []

    for index, header in enumerate(headers):
        mapping = match_column_name(
            header,
            semantic_fields=semantic_fields,
        )

        results.append({
            "source_column_index": index,
            "source_column_name": (
                str(header).strip()
                if header is not None
                else ""
            ),
            "mapping": mapping,
        })

    return results
