import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
    
from app.db import initialize_database
from app.table_extraction.table_backfill import (
    backfill_document_tables,
)


if __name__ == "__main__":
    initialize_database()

    result = backfill_document_tables(
        batch_size=10,
    )

    if result["failed"]:
        raise SystemExit(1)
