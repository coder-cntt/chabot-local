
import json
import sqlite3

import pytest

from app.table_extraction import semantic_mapping_service as service


@pytest.fixture
def fake_db(monkeypatch):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript("""
        CREATE TABLE extracted_tables (
            id INTEGER PRIMARY KEY
        );

        CREATE TABLE semantic_fields (
            id INTEGER PRIMARY KEY,
            canonical_key TEXT NOT NULL,
            canonical_name TEXT NOT NULL,
            data_type TEXT NOT NULL,
            unit TEXT,
            aggregation_method TEXT NOT NULL
        );

        CREATE TABLE table_column_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            extracted_table_id INTEGER NOT NULL,
            source_column_index INTEGER NOT NULL,
            source_column_name TEXT NOT NULL,
            semantic_field_id INTEGER NOT NULL,
            confidence REAL NOT NULL,
            mapping_method TEXT NOT NULL,
            status TEXT NOT NULL,
            evidence_json TEXT,
            UNIQUE(extracted_table_id, source_column_index),
            FOREIGN KEY(extracted_table_id)
                REFERENCES extracted_tables(id),
            FOREIGN KEY(semantic_field_id)
                REFERENCES semantic_fields(id)
        );
    """)

    conn.execute("INSERT INTO extracted_tables(id) VALUES (10)")
    conn.execute("""
        INSERT INTO semantic_fields
        VALUES (1, 'implementing_unit', 'Đơn vị thực hiện',
                'text', NULL, 'none')
    """)
    conn.execute("""
        INSERT INTO semantic_fields
        VALUES (2, 'report_date', 'Ngày báo cáo',
                'date', NULL, 'none')
    """)
    conn.commit()

    monkeypatch.setattr(
        service,
        "get_connection",
        lambda: conn,
    )

    yield conn
    conn.close()


def test_rule_mapping_is_saved(fake_db, monkeypatch):
    monkeypatch.setattr(
        service,
        "map_table_columns",
        lambda headers: [
            {
                "source_column_index": 0,
                "source_column_name": headers[0],
                "mapping": {
                    "source_column_index": 0,
                    "source_column_name": headers[0],
                    "semantic_field_id": 1,
                    "canonical_key": "implementing_unit",
                    "confidence": 1.0,
                    "mapping_method": "rule",
                    "status": "approved",
                    "evidence": {"rule_type": "exact_alias"},
                },
            }
        ],
    )

    monkeypatch.setattr(
        service,
        "suggest_column_mappings",
        lambda **kwargs: pytest.fail(
            "Không được gọi LLM khi Rule Engine đã nhận diện cột."
        ),
    )

    result = service.run_semantic_mapping_for_table(
        10,
        ["Đơn vị thực hiện"],
    )

    assert result["mapped_columns"] == 1
    assert result["rule_mapped"] == 1
    assert result["llm_suggested"] == 0

    saved = service.get_table_column_mappings(10)
    assert saved[0]["status"] == "approved"
    assert saved[0]["canonical_key"] == "implementing_unit"


def test_llm_only_receives_unmatched_columns(
    fake_db,
    monkeypatch,
):
    def fake_rules(headers):
        return [
            {
                "source_column_index": 0,
                "source_column_name": headers[0],
                "mapping": {
                    "source_column_index": 0,
                    "source_column_name": headers[0],
                    "semantic_field_id": 1,
                    "confidence": 1.0,
                    "mapping_method": "rule",
                    "status": "approved",
                    "evidence": {},
                },
            },
            {
                "source_column_index": 1,
                "source_column_name": headers[1],
                "mapping": None,
            },
        ]

    monkeypatch.setattr(
        service,
        "map_table_columns",
        fake_rules,
    )

    def fake_llm(**kwargs):
        assert kwargs["headers"] == ["Ngày lập báo cáo"]
        assert kwargs["sample_rows"] == [["18/12/2026"]]

        return [{
            "source_column_index": 0,
            "source_column_name": "Ngày lập báo cáo",
            "semantic_field_id": 2,
            "confidence": 0.9,
            "mapping_method": "llm",
            "status": "suggested",
            "evidence": {"explanation": "Ngày báo cáo"},
        }]

    monkeypatch.setattr(
        service,
        "suggest_column_mappings",
        fake_llm,
    )

    result = service.run_semantic_mapping_for_table(
        10,
        ["Đơn vị thực hiện", "Ngày lập báo cáo"],
        sample_rows=[
            ["Phòng A", "18/12/2026"]
        ],
    )

    assert result["mapped_columns"] == 2
    assert result["rule_mapped"] == 1
    assert result["llm_suggested"] == 1

    saved = service.get_table_column_mappings(10)

    assert saved[0]["source_column_index"] == 0
    assert saved[0]["status"] == "approved"

    assert saved[1]["source_column_index"] == 1
    assert saved[1]["status"] == "suggested"


def test_rerun_replaces_old_mappings(fake_db):
    old_mapping = {
        "source_column_index": 0,
        "source_column_name": "Cột cũ",
        "semantic_field_id": 1,
        "confidence": 1.0,
        "mapping_method": "rule",
        "status": "approved",
        "evidence": {},
    }

    service.save_table_column_mappings(10, [old_mapping])

    new_mapping = {
        "source_column_index": 1,
        "source_column_name": "Ngày báo cáo",
        "semantic_field_id": 2,
        "confidence": 0.9,
        "mapping_method": "llm",
        "status": "suggested",
        "evidence": {},
    }

    service.save_table_column_mappings(10, [new_mapping])

    saved = service.get_table_column_mappings(10)

    assert len(saved) == 1
    assert saved[0]["source_column_index"] == 1


def test_missing_table_is_rejected(fake_db):
    with pytest.raises(ValueError):
        service.save_table_column_mappings(999, [])


def test_duplicate_column_index_is_rejected(fake_db):
    mapping = {
        "source_column_index": 0,
        "source_column_name": "Ngày",
        "semantic_field_id": 2,
        "confidence": 0.9,
        "mapping_method": "llm",
        "status": "suggested",
        "evidence": {},
    }

    with pytest.raises(ValueError):
        service.save_table_column_mappings(
            10,
            [mapping, mapping],
        )


def test_invalid_semantic_field_is_rejected(fake_db):
    mapping = {
        "source_column_index": 0,
        "source_column_name": "Ngày",
        "semantic_field_id": 999,
        "confidence": 0.9,
        "mapping_method": "llm",
        "status": "suggested",
        "evidence": {},
    }

    with pytest.raises(sqlite3.IntegrityError):
        service.save_table_column_mappings(10, [mapping])
