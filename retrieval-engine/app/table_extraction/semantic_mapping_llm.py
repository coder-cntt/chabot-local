
import json
import re

from app.llm_client import chat_completion
from app.table_extraction.semantic_fields import list_semantic_fields


class SemanticMappingError(Exception):
    """Lỗi khi xử lý kết quả semantic mapping từ LLM."""


SYSTEM_PROMPT = """
Bạn là hệ thống nhận diện ý nghĩa các cột trong bảng báo cáo tiếng Việt.

Nhiệm vụ:
- Đối chiếu từng cột với danh mục semantic fields được cung cấp.
- Chỉ chọn canonical_key có trong danh mục.
- Không tự tạo canonical_key mới.
- Không suy diễn khi không đủ bằng chứng.
- Nếu không xác định được, đặt canonical_key là null.
- Chỉ trả về JSON hợp lệ, không Markdown, không giải thích bên ngoài JSON.

Định dạng bắt buộc:
{
  "mappings": [
    {
      "source_column_index": 0,
      "canonical_key": "implementing_unit",
      "confidence": 0.92,
      "evidence": "Tên cột thể hiện đơn vị thực hiện"
    }
  ]
}

Mỗi cột chỉ xuất hiện tối đa một lần.
"""


def _extract_json(content):
    """Đọc JSON thuần hoặc JSON nằm trong Markdown fence."""
    content = content.strip()

    content = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        content,
        flags=re.IGNORECASE,
    ).strip()

    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise SemanticMappingError(
            "LLM không trả về JSON hợp lệ."
        ) from exc


def _build_user_prompt(
    headers,
    header_rows,
    sample_rows,
    semantic_fields,
):
    # Giới hạn dữ liệu đưa vào prompt để phù hợp máy CPU/RAM 8GB.
    safe_headers = [
        str(value)[:200] if value is not None else ""
        for value in headers
    ]

    safe_header_rows = [
        [
            str(cell)[:200] if cell is not None else ""
            for cell in row[:len(headers)]
        ]
        for row in (header_rows or [])[:3]
        if isinstance(row, (list, tuple))
    ]

    safe_sample_rows = [
        [
            str(cell)[:150] if cell is not None else ""
            for cell in row[:len(headers)]
        ]
        for row in (sample_rows or [])[:5]
        if isinstance(row, (list, tuple))
    ]

    catalog = [
        {
            "canonical_key": field["canonical_key"],
            "canonical_name": field["canonical_name"],
            "description": field.get("description"),
            "data_type": field["data_type"],
            "unit": field.get("unit"),
        }
        for field in semantic_fields
    ]

    payload = {
        "headers": safe_headers,
        "header_rows": safe_header_rows,
        "sample_rows": safe_sample_rows,
        "allowed_semantic_fields": catalog,
    }

    return json.dumps(payload, ensure_ascii=False)


def suggest_column_mappings(
    headers,
    header_rows=None,
    sample_rows=None,
):
    """
    Đề xuất ánh xạ cột bằng Qwen3.

    Chỉ trả về các mapping hợp lệ.
    Mọi kết quả đều do ứng dụng gán:
      mapping_method = llm
      status = suggested
    """

    if not isinstance(headers, list) or not headers:
        raise ValueError("headers phải là list không rỗng.")

    fields = list_semantic_fields(active_only=True)

    if not fields:
        raise SemanticMappingError(
            "Danh mục semantic_fields đang trống."
        )

    allowed_fields = {
        field["canonical_key"]: field
        for field in fields
    }

    prompt = _build_user_prompt(
        headers=headers,
        header_rows=header_rows,
        sample_rows=sample_rows,
        semantic_fields=fields,
    )

    content = chat_completion(
        SYSTEM_PROMPT,
        prompt,
    )

    result = _extract_json(content)

    if not isinstance(result, dict):
        raise SemanticMappingError("JSON phải là object.")

    mappings = result.get("mappings")

    if not isinstance(mappings, list):
        raise SemanticMappingError(
            "JSON phải có trường mappings dạng list."
        )

    validated = []
    seen_indexes = set()

    for item in mappings:
        if not isinstance(item, dict):
            raise SemanticMappingError(
                "Một mapping không phải object."
            )

        index = item.get("source_column_index")
        canonical_key = item.get("canonical_key")
        confidence = item.get("confidence")
        evidence = item.get("evidence", "")

        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or index < 0
            or index >= len(headers)
        ):
            raise SemanticMappingError(
                f"source_column_index không hợp lệ: {index}"
            )

        if index in seen_indexes:
            raise SemanticMappingError(
                f"Trùng source_column_index: {index}"
            )

        seen_indexes.add(index)

        # null nghĩa là LLM không đủ căn cứ để ánh xạ.
        if canonical_key is None:
            continue

        if canonical_key not in allowed_fields:
            raise SemanticMappingError(
                f"canonical_key không nằm trong danh mục: {canonical_key}"
            )

        if (
            not isinstance(confidence, (int, float))
            or isinstance(confidence, bool)
            or not 0 <= confidence <= 1
        ):
            raise SemanticMappingError(
                f"confidence không hợp lệ tại cột {index}."
            )

        if not isinstance(evidence, str):
            raise SemanticMappingError(
                f"evidence không hợp lệ tại cột {index}."
            )

        field = allowed_fields[canonical_key]

        validated.append({
            "source_column_index": index,
            "source_column_name": str(headers[index]).strip(),
            "semantic_field_id": field["id"],
            "canonical_key": canonical_key,
            "confidence": float(confidence),
            "mapping_method": "llm",
            "status": "suggested",
            "evidence": {
                "explanation": evidence[:500],
                "rule_type": "llm_semantic_inference",
            },
        })

    return validated
