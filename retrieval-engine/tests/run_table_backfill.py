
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
