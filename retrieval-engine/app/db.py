
import sqlite3

from app.config import SQLITE_DB_PATH, DATA_DIR


def get_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        str(SQLITE_DB_PATH),
        timeout=30
    )

    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 30000")

    return conn


def initialize_database():
    conn = get_connection()

    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    file_type TEXT,
                    file_path TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    page_number INTEGER,
                    section_title TEXT,
                    FOREIGN KEY (document_id)
                        REFERENCES documents(id) ON DELETE CASCADE
                )
            """)

            # Migration: bổ sung các cột nếu database cũ chưa có
            existing_columns = {
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(documents)"
                ).fetchall()
            }

            migrations = {
                "file_hash": "TEXT",
                "index_status": "TEXT NOT NULL DEFAULT 'pending'",
                "error_message": "TEXT",
                "indexed_at": "DATETIME",

                "table_extraction_status": (
                    "TEXT NOT NULL DEFAULT 'pending'"
                ),
                "table_extraction_error": "TEXT",
                "tables_extracted_at": "DATETIME",
            }

            for column_name, column_type in migrations.items():
                if column_name not in existing_columns:
                    conn.execute(
                        f"ALTER TABLE documents "
                        f"ADD COLUMN {column_name} {column_type}"
                    )

            conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_documents_file_hash
                ON documents(file_hash)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_chunks_document_id
                ON chunks(document_id)
            """)

            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
                USING fts5(chunk_id UNINDEXED, content)
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS extracted_tables (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    document_id INTEGER NOT NULL,

                    page_number INTEGER NOT NULL,
                    table_number INTEGER NOT NULL,

                    bbox_json TEXT,

                    headers_json TEXT NOT NULL,
                    header_rows_json TEXT NOT NULL,
                    raw_rows_json TEXT NOT NULL,
                    rows_json TEXT NOT NULL,

                    header_row_count INTEGER NOT NULL DEFAULT 1,
                    fill_merged_headers INTEGER NOT NULL DEFAULT 0,

                    column_count INTEGER NOT NULL DEFAULT 0,
                    row_count INTEGER NOT NULL DEFAULT 0,

                    extracted_at DATETIME
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (document_id)
                        REFERENCES documents(id)
                        ON DELETE CASCADE,

                    UNIQUE (
                        document_id,
                        page_number,
                        table_number
                    )
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_extracted_tables_document
                ON extracted_tables(document_id)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_extracted_tables_page
                ON extracted_tables(
                    document_id,
                    page_number
                )
            """)


            # Danh mục các trường dữ liệu chuẩn dùng chung.
            conn.execute("""
                CREATE TABLE IF NOT EXISTS semantic_fields (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    canonical_key TEXT NOT NULL UNIQUE,
                    canonical_name TEXT NOT NULL,
                    description TEXT,

                    data_type TEXT NOT NULL DEFAULT 'text'
                        CHECK (
                            data_type IN (
                                'text',
                                'number',
                                'integer',
                                'date',
                                'datetime',
                                'boolean'
                            )
                        ),

                    unit TEXT,

                    aggregation_method TEXT NOT NULL DEFAULT 'none'
                        CHECK (
                            aggregation_method IN (
                                'none',
                                'sum',
                                'avg',
                                'count',
                                'min',
                                'max'
                            )
                        ),

                    is_active INTEGER NOT NULL DEFAULT 1
                        CHECK (is_active IN (0, 1)),

                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Lưu kết quả ánh xạ từng cột của bảng PDF.
            conn.execute("""
                CREATE TABLE IF NOT EXISTS table_column_mappings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    extracted_table_id INTEGER NOT NULL,

                    source_column_index INTEGER NOT NULL
                        CHECK (source_column_index >= 0),

                    source_column_name TEXT NOT NULL,

                    semantic_field_id INTEGER,

                    confidence REAL
                        CHECK (
                            confidence IS NULL
                            OR (
                                confidence >= 0
                                AND confidence <= 1
                            )
                        ),

                    mapping_method TEXT NOT NULL DEFAULT 'manual'
                        CHECK (
                            mapping_method IN (
                                'rule',
                                'llm',
                                'manual'
                            )
                        ),

                    status TEXT NOT NULL DEFAULT 'suggested'
                        CHECK (
                            status IN (
                                'suggested',
                                'approved',
                                'rejected'
                            )
                        ),

                    evidence_json TEXT,

                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (extracted_table_id)
                        REFERENCES extracted_tables(id)
                        ON DELETE CASCADE,

                    FOREIGN KEY (semantic_field_id)
                        REFERENCES semantic_fields(id)
                        ON DELETE SET NULL,

                    UNIQUE (
                        extracted_table_id,
                        source_column_index
                    )
                )
            """)

            # Theo dõi trạng thái semantic mapping của từng bảng.
            conn.execute("""
                CREATE TABLE IF NOT EXISTS semantic_mapping_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    extracted_table_id INTEGER NOT NULL UNIQUE,

                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK (
                            status IN (
                                'pending',
                                'processing',
                                'completed',
                                'failed'
                            )
                        ),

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

                    FOREIGN KEY (extracted_table_id)
                        REFERENCES extracted_tables(id)
                        ON DELETE CASCADE
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_semantic_mapping_runs_status
                ON semantic_mapping_runs(status)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_semantic_fields_canonical_key
                ON semantic_fields(canonical_key)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_table_column_mappings_table
                ON table_column_mappings(extracted_table_id)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_table_column_mappings_semantic_field
                ON table_column_mappings(semantic_field_id)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_table_column_mappings_status
                ON table_column_mappings(status)
            """)


            # Theo dõi tiến trình semantic mapping cho từng bảng.
            conn.execute("""
                CREATE TABLE IF NOT EXISTS semantic_mapping_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    extracted_table_id INTEGER NOT NULL UNIQUE,

                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK (
                            status IN (
                                'pending',
                                'processing',
                                'completed',
                                'failed'
                            )
                        ),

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

                    FOREIGN KEY (extracted_table_id)
                        REFERENCES extracted_tables(id)
                        ON DELETE CASCADE
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_semantic_mapping_runs_status
                ON semantic_mapping_runs(status)
            """)

    finally:
        conn.close()


def insert_document_with_chunks(
    filename,
    file_type,
    file_path,
    file_hash,
    chunks
):
    """
    Ghi document, chunks và FTS5 trong cùng một
    transaction SQLite.
    """

    conn = get_connection()

    try:
        with conn:
            cursor = conn.execute("""
                INSERT INTO documents (
                    filename,
                    file_type,
                    file_path,
                    file_hash,
                    index_status
                )
                VALUES (?, ?, ?, ?, 'pending')
            """, (
                filename,
                file_type,
                file_path,
                file_hash
            ))

            document_id = cursor.lastrowid
            qdrant_chunks = []

            for chunk in chunks:
                cursor = conn.execute("""
                    INSERT INTO chunks (
                        document_id,
                        chunk_index,
                        content,
                        page_number,
                        section_title
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    document_id,
                    chunk["chunk_index"],
                    chunk["content"],
                    chunk.get("page_number"),
                    chunk.get("section_title")
                ))

                chunk_id = cursor.lastrowid

                conn.execute("""
                    INSERT INTO chunks_fts (
                        chunk_id,
                        content
                    )
                    VALUES (?, ?)
                """, (
                    str(chunk_id),
                    chunk["content"]
                ))

                qdrant_chunks.append({
                    "id": chunk_id,
                    "document_id": document_id,
                    "chunk_index": chunk["chunk_index"],
                    "content": chunk["content"],
                    "page_number": chunk.get("page_number"),
                    "section_title": chunk.get("section_title"),
                    "filename": filename,
                    "file_type": file_type,
                    "file_path": file_path,
                })

            return document_id, qdrant_chunks

    finally:
        conn.close()


def get_document_by_hash(file_hash):
    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT *
            FROM documents
            WHERE file_hash = ?
        """, (file_hash,)).fetchone()

        return dict(row) if row else None

    finally:
        conn.close()


def get_chunks_for_document(document_id):
    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                c.id,
                c.document_id,
                c.chunk_index,
                c.content,
                c.page_number,
                c.section_title,
                d.filename,
                d.file_type,
                d.file_path
            FROM chunks c
            JOIN documents d
                ON d.id = c.document_id
            WHERE c.document_id = ?
            ORDER BY c.chunk_index
        """, (document_id,)).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def update_document_index_status(
    document_id,
    status,
    error_message=None
):
    if status not in ("pending", "indexed", "failed"):
        raise ValueError("Trạng thái index không hợp lệ")

    conn = get_connection()

    try:
        with conn:
            if status == "indexed":
                conn.execute("""
                    UPDATE documents
                    SET index_status = ?,
                        error_message = NULL,
                        indexed_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (status, document_id))

            else:
                conn.execute("""
                    UPDATE documents
                    SET index_status = ?,
                        error_message = ?,
                        indexed_at = NULL
                    WHERE id = ?
                """, (
                    status,
                    error_message,
                    document_id
                ))

    finally:
        conn.close()


def rebuild_fts_index():
    conn = get_connection()

    try:
        with conn:
            conn.execute("DELETE FROM chunks_fts")

            conn.execute("""
                INSERT INTO chunks_fts (chunk_id, content)
                SELECT id, content
                FROM chunks
            """)

    finally:
        conn.close()


def get_all_chunks():
    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                c.id,
                c.document_id,
                c.chunk_index,
                c.content,
                c.page_number,
                c.section_title,
                d.filename,
                d.file_type,
                d.file_path
            FROM chunks c
            JOIN documents d
                ON d.id = c.document_id
            ORDER BY c.id
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_chunks_by_ids(chunk_ids):
    if not chunk_ids:
        return []

    ids = list(dict.fromkeys(int(x) for x in chunk_ids))
    placeholders = ",".join("?" for _ in ids)

    conn = get_connection()

    try:
        rows = conn.execute(
            f"""
            SELECT
                c.id,
                c.document_id,
                c.chunk_index,
                c.content,
                c.page_number,
                c.section_title,
                d.filename,
                d.file_type,
                d.file_path
            FROM chunks c
            JOIN documents d
                ON d.id = c.document_id
            WHERE c.id IN ({placeholders})
            """,
            ids
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def list_documents(limit=50, offset=0):
    """Lấy danh sách tài liệu kèm số chunks."""

    if limit <= 0 or offset < 0:
        raise ValueError("limit hoặc offset không hợp lệ")

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                d.id,
                d.filename,
                d.file_type,
                d.file_path,
                d.file_hash,
                d.index_status,
                d.error_message,
                d.created_at,
                d.indexed_at,
                COUNT(c.id) AS chunk_count
            FROM documents d
            LEFT JOIN chunks c
                ON c.document_id = d.id
            GROUP BY d.id
            ORDER BY d.created_at DESC, d.id DESC
            LIMIT ? OFFSET ?
        """, (limit, offset)).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_document_detail(document_id):
    """Lấy thông tin chi tiết một tài liệu."""

    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT
                d.id,
                d.filename,
                d.file_type,
                d.file_path,
                d.file_hash,
                d.index_status,
                d.error_message,
                d.created_at,
                d.indexed_at,
                COUNT(c.id) AS chunk_count,
                COUNT(DISTINCT c.page_number) AS page_count
            FROM documents d
            LEFT JOIN chunks c
                ON c.document_id = d.id
            WHERE d.id = ?
            GROUP BY d.id
        """, (document_id,)).fetchone()

        return dict(row) if row else None

    finally:
        conn.close()


def delete_document_records(document_id):
    """
    Xóa dữ liệu của một tài liệu trong SQLite và FTS5.

    Chỉ gọi hàm này sau khi đã xóa vector Qdrant thành công.
    """

    conn = get_connection()

    try:
        with conn:
            document = conn.execute("""
                SELECT id
                FROM documents
                WHERE id = ?
            """, (document_id,)).fetchone()

            if not document:
                return False

            chunk_rows = conn.execute("""
                SELECT id
                FROM chunks
                WHERE document_id = ?
            """, (document_id,)).fetchall()

            chunk_ids = [str(row["id"]) for row in chunk_rows]

            if chunk_ids:
                placeholders = ",".join(
                    "?" for _ in chunk_ids
                )

                conn.execute(
                    f"""
                    DELETE FROM chunks_fts
                    WHERE chunk_id IN ({placeholders})
                    """,
                    chunk_ids
                )

            conn.execute("""
                DELETE FROM chunks
                WHERE document_id = ?
            """, (document_id,))

            conn.execute("""
                DELETE FROM documents
                WHERE id = ?
            """, (document_id,))

        return True

    finally:
        conn.close()


def get_document_statistics():
    """Thống kê tổng quan kho tài liệu."""

    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT
                COUNT(*) AS total_documents,

                SUM(
                    CASE WHEN index_status = 'indexed'
                    THEN 1 ELSE 0 END
                ) AS indexed_documents,

                SUM(
                    CASE WHEN index_status = 'pending'
                    THEN 1 ELSE 0 END
                ) AS pending_documents,

                SUM(
                    CASE WHEN index_status = 'failed'
                    THEN 1 ELSE 0 END
                ) AS failed_documents

            FROM documents
        """).fetchone()

        chunk_count = conn.execute("""
            SELECT COUNT(*) FROM chunks
        """).fetchone()[0]

        result = dict(row)
        result["total_chunks"] = chunk_count

        for key in (
            "indexed_documents",
            "pending_documents",
            "failed_documents",
        ):
            result[key] = result[key] or 0

        return result

    finally:
        conn.close()


def get_documents_by_ids(document_ids):
    """
    Lấy thông tin các tài liệu từ SQLite theo danh sách document_id.
    Trả về dictionary có khóa là document_id.
    """
    ids = list(set(int(document_id) for document_id in document_ids))

    if not ids:
        return {}

    placeholders = ",".join("?" for _ in ids)

    conn = get_connection()

    try:
        rows = conn.execute(
            f"""
            SELECT
                id,
                filename,
                file_type,
                file_path,
                created_at,
                indexed_at,
                index_status
            FROM documents
            WHERE id IN ({placeholders})
            """,
            ids
        ).fetchall()

        return {
            int(row["id"]): dict(row)
            for row in rows
        }

    finally:
        conn.close()

def update_document_table_extraction_status(
    document_id,
    status,
    error_message=None,
):
    if status not in ("pending", "completed", "failed"):
        raise ValueError(
            "Trạng thái trích xuất bảng không hợp lệ."
        )

    conn = get_connection()

    try:
        with conn:
            if status == "completed":
                conn.execute(
                    """
                    UPDATE documents
                    SET table_extraction_status = ?,
                        table_extraction_error = NULL,
                        tables_extracted_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (status, document_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE documents
                    SET table_extraction_status = ?,
                        table_extraction_error = ?,
                        tables_extracted_at = NULL
                    WHERE id = ?
                    """,
                    (status, error_message, document_id),
                )
    finally:
        conn.close()


def list_documents_for_table_backfill(
    limit=20,
    offset=0,
):
    if limit <= 0 or offset < 0:
        raise ValueError("limit hoặc offset không hợp lệ.")

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                id,
                filename,
                file_path,
                table_extraction_status
            FROM documents
            WHERE index_status = 'indexed'
              AND file_type = 'pdf'
              AND table_extraction_status = 'pending'
            ORDER BY id
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()