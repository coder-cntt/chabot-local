
import sqlite3
import sqlite_vec
from pathlib import Path

# Duong dan goc du an
BASE_DIR = Path(__file__).resolve().parents[2]

# Vi tri database
DB_DIR = BASE_DIR / "data"
DB_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DB_DIR / "rag.db"


def initialize_database():
    print("Dang khoi tao SQLite Database...")

    conn = sqlite3.connect(DB_PATH)

    # Nap sqlite-vec
    sqlite_vec.load(conn)

    # Bang luu tai lieu goc
    conn.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_type TEXT,
            file_path TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Bang luu cac doan van ban
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            page_number INTEGER,
            section_title TEXT,
            FOREIGN KEY (document_id)
                REFERENCES documents(id)
                ON DELETE CASCADE
        )
    """)

    # Bang vector: 384 chieu
    conn.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunks
        USING vec0(
            embedding float[384]
        )
    """)

    # Bang tim kiem toan van FTS5
    conn.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
        USING fts5(
            chunk_id UNINDEXED,
            content
        )
    """)

    conn.commit()
    conn.close()

    print("Khoi tao database thanh cong!")
    print("Database:", DB_PATH)


if __name__ == "__main__":
    initialize_database()
