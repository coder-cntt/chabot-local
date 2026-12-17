
from pathlib import Path
import pymupdf

from .table_detector import detect_tables
from .table_normalizer import normalize_table


def extract_tables_from_pdf(
    pdf_path: str,
    header_row_count: int = 1,
    fill_merged_headers: bool = False,
) -> list[dict]:
    """
    Trích xuất bảng từ PDF có lớp văn bản.

    Giữ lại:
    - Tên và đường dẫn file nguồn.
    - Số trang và vị trí bảng.
    - Tiêu đề đã chuẩn hóa.
    - Các hàng tiêu đề.
    - Dữ liệu gốc đã chuẩn hóa.
    - Số hàng và số cột.

    Lưu ý:
    header_row_count và fill_merged_headers hiện được áp dụng
    chung cho tất cả bảng trong một lần xử lý PDF.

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

    if header_row_count < 0:
        raise ValueError(
            "header_row_count không được âm."
        )

    extracted_tables = []

    with pymupdf.open(str(path)) as document:

        if document.is_encrypted:
            raise ValueError(
                "PDF đang được mã hóa hoặc yêu cầu mật khẩu."
            )

        for page_index, page in enumerate(document):

            page_text = page.get_text("text")

            if not page_text or not page_text.strip():
                continue

            tables = detect_tables(page)

            for table_index, table in enumerate(tables):

                raw_rows = table.extract()

                if not raw_rows:
                    continue

                normalized = normalize_table(
                    raw_rows,
                    header_row_count=header_row_count,
                    fill_merged_headers=fill_merged_headers,
                )

                if normalized["column_count"] == 0:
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
                    "header_rows": normalized["header_rows"],
                    "raw_rows": normalized["raw_rows"],
                    "rows": normalized["rows"],

                    "column_count": normalized["column_count"],
                    "row_count": normalized["row_count"],

                    "header_row_count": header_row_count,
                    "fill_merged_headers": fill_merged_headers,
                })

    return extracted_tables
