from pathlib import Path
import fitz

from .table_detector import detect_tables
from .table_normalizer import normalize_table


def extract_tables_from_pdf(
    pdf_path: str
) -> list[dict]:
    """
    Trích xuất toàn bộ bảng từ PDF có lớp văn bản.

    Kết quả giữ:
    - Tên file nguồn.
    - Số trang.
    - Vị trí bảng.
    - Tiêu đề cột.
    - Dữ liệu từng dòng.
    - Số hàng và số cột.

    Không sử dụng OCR.
    """

    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy PDF: {path}"
        )

    if path.suffix.lower() != ".pdf":
        raise ValueError(
            "File đầu vào phải có định dạng PDF."
        )

    extracted_tables = []

    with fitz.open(str(path)) as document:

        if document.is_encrypted:
            raise ValueError(
                "PDF đang được mã hóa hoặc yêu cầu mật khẩu."
            )

        for page_index, page in enumerate(document):

            # Không xử lý trang không có văn bản.
            page_text = page.get_text("text")

            if not page_text or not page_text.strip():
                continue

            tables = detect_tables(page)

            for table_index, table in enumerate(tables):

                raw_rows = table.extract()

                if not raw_rows:
                    continue

                normalized = normalize_table(
                    raw_rows
                )

                if not normalized["headers"]:
                    continue

                # Bỏ bảng không có dữ liệu thực chất.
                if normalized["row_count"] == 0:
                    continue

                extracted_tables.append({
                    "document_name": path.name,
                    "document_path": str(path.resolve()),
                    "page_number": page_index + 1,
                    "table_number": table_index + 1,
                    "bbox": list(table.bbox),
                    "headers": normalized["headers"],
                    "rows": normalized["rows"],
                    "column_count": normalized["column_count"],
                    "row_count": normalized["row_count"],
                })

    return extracted_tables