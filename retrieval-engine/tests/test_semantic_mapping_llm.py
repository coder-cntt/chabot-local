
import json
import pytest

from app.table_extraction import semantic_mapping_llm as service


FIELDS = [
    {
        "id": 1,
        "canonical_key": "implementing_unit",
        "canonical_name": "Đơn vị thực hiện",
        "description": "Cơ quan hoặc đơn vị thực hiện nhiệm vụ",
        "data_type": "text",
        "unit": None,
    },
    {
        "id": 2,
        "canonical_key": "report_date",
        "canonical_name": "Ngày báo cáo",
        "description": "Ngày lập báo cáo",
        "data_type": "date",
        "unit": None,
    },
]


@pytest.fixture
def mock_llm(monkeypatch):
    monkeypatch.setattr(
        service,
        "list_semantic_fields",
        lambda active_only=True: FIELDS,
    )

    def set_response(content):
        monkeypatch.setattr(
            service,
            "chat_completion",
            lambda system, user: content,
        )

    return set_response


def test_suggest_valid_mapping(mock_llm):
    mock_llm(json.dumps({
        "mappings": [
            {
                "source_column_index": 0,
                "canonical_key": "implementing_unit",
                "confidence": 0.95,
                "evidence": "Tên cột thể hiện đơn vị thực hiện",
            }
        ]
    }, ensure_ascii=False))

    result = service.suggest_column_mappings(
        headers=["Cơ quan triển khai", "Ghi chú"],
        sample_rows=[["Phòng A", "Hoàn thành"]],
    )

    assert len(result) == 1
    assert result[0]["source_column_index"] == 0
    assert result[0]["semantic_field_id"] == 1
    assert result[0]["mapping_method"] == "llm"
    assert result[0]["status"] == "suggested"


def test_unknown_column_is_not_mapped(mock_llm):
    mock_llm('{"mappings": [{"source_column_index": 0, "canonical_key": null}]}')

    result = service.suggest_column_mappings(["Cột chưa rõ"])

    assert result == []


def test_invalid_json_is_rejected(mock_llm):
    mock_llm("Đây không phải JSON")

    with pytest.raises(service.SemanticMappingError):
        service.suggest_column_mappings(["Đơn vị"])


def test_markdown_json_fence_is_supported(mock_llm):
    mock_llm("""```json
    {
      "mappings": [{
        "source_column_index": 0,
        "canonical_key": "report_date",
        "confidence": 0.9,
        "evidence": "Ngày lập báo cáo"
      }]
    }
    ```""")

    result = service.suggest_column_mappings(["Ngày lập"])

    assert len(result) == 1
    assert result[0]["canonical_key"] == "report_date"


def test_unknown_canonical_key_is_rejected(mock_llm):
    mock_llm(json.dumps({
        "mappings": [{
            "source_column_index": 0,
            "canonical_key": "unknown_field",
            "confidence": 0.9,
            "evidence": "test",
        }]
    }))

    with pytest.raises(service.SemanticMappingError):
        service.suggest_column_mappings(["Tên cột"])


def test_duplicate_column_index_is_rejected(mock_llm):
    mock_llm(json.dumps({
        "mappings": [
            {
                "source_column_index": 0,
                "canonical_key": "report_date",
                "confidence": 0.9,
                "evidence": "Ngày",
            },
            {
                "source_column_index": 0,
                "canonical_key": "implementing_unit",
                "confidence": 0.9,
                "evidence": "Đơn vị",
            },
        ]
    }))

    with pytest.raises(service.SemanticMappingError):
        service.suggest_column_mappings(["Cột A"])


def test_out_of_range_column_index_is_rejected(mock_llm):
    mock_llm(json.dumps({
        "mappings": [{
            "source_column_index": 5,
            "canonical_key": "report_date",
            "confidence": 0.9,
            "evidence": "Ngày",
        }]
    }))

    with pytest.raises(service.SemanticMappingError):
        service.suggest_column_mappings(["Cột A"])


def test_invalid_confidence_is_rejected(mock_llm):
    mock_llm(json.dumps({
        "mappings": [{
            "source_column_index": 0,
            "canonical_key": "report_date",
            "confidence": 1.5,
            "evidence": "Ngày",
        }]
    }))

    with pytest.raises(service.SemanticMappingError):
        service.suggest_column_mappings(["Ngày"])


def test_empty_headers_are_rejected(mock_llm):
    with pytest.raises(ValueError):
        service.suggest_column_mappings([])
