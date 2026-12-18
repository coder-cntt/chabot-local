
import json
import sqlite3

import pytest

from app.table_extraction import semantic_mapping_runner as runner


@pytest.fixture
def fake_db(tmp_path, monkeypatch):
    db_path = tmp_path / "semantic_mapping_test.db"

    def get_connection():
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    conn = get_connection()

    conn.executescript("""
        CREATE TABLE documents (
            id INTEGER PRIMARY KEY
        );

        CREATE TABLE extracted_tables (
            id INTEGER PRIMARY KEY,
            document_id INTEGER NOT NULL,
            page_number INTEGER NOT NULL,
            table_number INTEGER NOT NULL,
            headers_json TEXT NOT NULL,
            header_rows_json TEXT NOT NULL,
            rows_json TEXT NOT NULL,
            FOREIGN KEY(document_id)
                REFERENCES documents(id)
                ON DELETE CASCADE
        );

        CREATE TABLE semantic_mapping_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            extracted_table_id INTEGER NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'pending',
            total_columns INTEGER NOT NULL DEFAULT 0,
            mapped_columns INTEGER NOT NULL DEFAULT 0,
            rule_mapped INTEGER NOT NULL DEFAULT 0,
            llm_suggested INTEGER NOT NULL DEFAULT 0,
            unmapped_columns INTEGER NOT NULL DEFAULT 0,
            error_message TEXT,
            started_at DATETIME,
            completed_at DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(extracted_table_id)
                REFERENCES extracted_tables(id)
                ON DELETE CASCADE
        );
    """)

    conn.execute("INSERT INTO documents(id) VALUES (1)")
    conn.commit()
    conn.close()

    monkeypatch.setattr(
        runner,
        "get_connection",
        get_connection,
    )

    yield get_connection

    cleanup = get_connection()
    cleanup.close()


def insert_table(get_connection, table_id, headers=None, rows=None):
    headers = headers or ["Đơn vị thực hiện", "Ngày báo cáo"]
    rows = rows or [["Phòng A", "18/12/2026"]]

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO extracted_tables (
                id,
                document_id,
                page_number,
                table_number,
                headers_json,
                header_rows_json,
                rows_json
            )
            VALUES (?, 1, 1, ?, ?, ?, ?)
        """, (
            table_id,
            table_id,
            json.dumps(headers, ensure_ascii=False),
            json.dumps([headers], ensure_ascii=False),
            json.dumps(rows, ensure_ascii=False),
        ))

        conn.commit()

    finally:
        conn.close()


def mapping_result(table_id, total=2, mapped=2,
                   rule=1, llm=1, unmapped=0):
    return {
        "extracted_table_id": table_id,
        "total_columns": total,
        "mapped_columns": mapped,
        "unmapped_columns": unmapped,
        "rule_mapped": rule,
        "llm_suggested": llm,
    }


def read_run(get_connection, table_id):
    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT *
            FROM semantic_mapping_runs
            WHERE extracted_table_id = ?
        """, (table_id,)).fetchone()

        return dict(row) if row else None

    finally:
        conn.close()


def test_new_table_is_mapped_and_completed(
    fake_db,
    monkeypatch,
):
    insert_table(fake_db, 10)

    calls = []

    def fake_service(**kwargs):
        calls.append(kwargs)

        return mapping_result(
            kwargs["extracted_table_id"]
        )

    monkeypatch.setattr(
        runner,
        "run_semantic_mapping_for_table",
        fake_service,
    )

    result = runner.run_semantic_mapping_batch()

    assert result["processed"] == 1
    assert result["completed"] == 1
    assert result["failed"] == 0

    assert len(calls) == 1
    assert calls[0]["extracted_table_id"] == 10
    assert len(calls[0]["sample_rows"]) == 1

    saved = read_run(fake_db, 10)

    assert saved["status"] == "completed"
    assert saved["total_columns"] == 2
    assert saved["mapped_columns"] == 2
    assert saved["rule_mapped"] == 1
    assert saved["llm_suggested"] == 1
    assert saved["unmapped_columns"] == 0


def test_completed_table_is_not_processed_again(
    fake_db,
    monkeypatch,
):
    insert_table(fake_db, 10)

    conn = fake_db()

    conn.execute("""
        INSERT INTO semantic_mapping_runs (
            extracted_table_id,
            status,
            total_columns,
            mapped_columns,
            completed_at
        )
        VALUES (10, 'completed', 2, 2, CURRENT_TIMESTAMP)
    """)

    conn.commit()
    conn.close()

    monkeypatch.setattr(
        runner,
        "run_semantic_mapping_for_table",
        lambda **kwargs: pytest.fail(
            "Không được chạy lại bảng completed."
        ),
    )

    result = runner.run_semantic_mapping_batch()

    assert result["processed"] == 0
    assert result["completed"] == 0
    assert result["skipped"] == 1


def test_failed_table_can_be_retried_in_next_run(
    fake_db,
    monkeypatch,
):
    insert_table(fake_db, 10)

    calls = {"count": 0}

    def fake_service(**kwargs):
        calls["count"] += 1

        if calls["count"] == 1:
            raise RuntimeError("Lỗi giả lập khi mapping.")

        return mapping_result(
            kwargs["extracted_table_id"]
        )

    monkeypatch.setattr(
        runner,
        "run_semantic_mapping_for_table",
        fake_service,
    )

    first = runner.run_semantic_mapping_batch()

    assert first["processed"] == 1
    assert first["failed"] == 1
    assert read_run(fake_db, 10)["status"] == "failed"

    second = runner.run_semantic_mapping_batch()

    assert second["processed"] == 1
    assert second["completed"] == 1
    assert second["failed"] == 0
    assert calls["count"] == 2

    assert read_run(fake_db, 10)["status"] == "completed"


def test_failed_table_is_not_retried_twice_in_same_run(
    fake_db,
    monkeypatch,
):
    insert_table(fake_db, 10)
    insert_table(fake_db, 11)

    calls = []

    def fake_service(**kwargs):
        table_id = kwargs["extracted_table_id"]
        calls.append(table_id)

        raise RuntimeError("Lỗi giả lập.")

    monkeypatch.setattr(
        runner,
        "run_semantic_mapping_for_table",
        fake_service,
    )

    result = runner.run_semantic_mapping_batch()

    assert result["processed"] == 2
    assert result["failed"] == 2

    assert calls.count(10) == 1
    assert calls.count(11) == 1


def test_table_without_mapping_is_still_completed(
    fake_db,
    monkeypatch,
):
    insert_table(fake_db, 10)

    monkeypatch.setattr(
        runner,
        "run_semantic_mapping_for_table",
        lambda **kwargs: mapping_result(
            kwargs["extracted_table_id"],
            total=2,
            mapped=0,
            rule=0,
            llm=0,
            unmapped=2,
        ),
    )

    result = runner.run_semantic_mapping_batch()

    assert result["completed"] == 1
    assert result["failed"] == 0
    assert result["mapped_columns"] == 0
    assert result["unmapped_columns"] == 2

    assert read_run(fake_db, 10)["status"] == "completed"


def test_statistics_are_aggregated_across_tables(
    fake_db,
    monkeypatch,
):
    insert_table(fake_db, 10)
    insert_table(fake_db, 11)

    def fake_service(**kwargs):
        table_id = kwargs["extracted_table_id"]

        if table_id == 10:
            return mapping_result(
                table_id,
                total=3,
                mapped=2,
                rule=2,
                llm=0,
                unmapped=1,
            )

        return mapping_result(
            table_id,
            total=4,
            mapped=3,
            rule=1,
            llm=2,
            unmapped=1,
        )

    monkeypatch.setattr(
        runner,
        "run_semantic_mapping_for_table",
        fake_service,
    )

    result = runner.run_semantic_mapping_batch(
        batch_size=1,
    )

    assert result["processed"] == 2
    assert result["completed"] == 2
    assert result["total_columns"] == 7
    assert result["mapped_columns"] == 5
    assert result["rule_mapped"] == 3
    assert result["llm_suggested"] == 2
    assert result["unmapped_columns"] == 2


def test_no_tables_returns_zero_summary(
    fake_db,
    monkeypatch,
):
    monkeypatch.setattr(
        runner,
        "run_semantic_mapping_for_table",
        lambda **kwargs: pytest.fail(
            "Không có bảng nên không được gọi service."
        ),
    )

    result = runner.run_semantic_mapping_batch()

    assert result["processed"] == 0
    assert result["completed"] == 0
    assert result["failed"] == 0
    assert result["total_columns"] == 0
    assert result["mapped_columns"] == 0


@pytest.mark.parametrize(
    "batch_size",
    [0, -1, 1.5, True],
)
def test_invalid_batch_size_is_rejected(
    batch_size,
):
    with pytest.raises(ValueError):
        runner.run_semantic_mapping_batch(
            batch_size=batch_size,
        )
