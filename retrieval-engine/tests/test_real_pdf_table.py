
import pymupdf
from pathlib import Path
from app.table_extraction.table_detector import detect_tables
from app.table_extraction.table_extractor import (
    extract_tables_from_pdf,
)

def test_detect_table_from_real_pdf(tmp_path):
    pdf_path = tmp_path / "sample_table.pdf"

    doc = pymupdf.open()
    page = doc.new_page(width=600, height=400)
    font_path = Path("C:/Windows/Fonts/arial.ttf")
    if not font_path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy font Arial: {font_path}"
        )

    page.insert_font(
        fontname="Vietnamese",
        fontfile=str(font_path),
    )

    # Tạo bảng 3 cột, 3 hàng bằng đường kẻ.
    x = [50, 220, 390, 550]
    y = [50, 110, 170, 230]

    for xpos in x:
        page.draw_line(
            (xpos, y[0]),
            (xpos, y[-1]),
        )

    for ypos in y:
        page.draw_line(
            (x[0], ypos),
            (x[-1], ypos),
        )

    # Nội dung các ô.
    values = [
        ["Đơn vị", "Tiếp nhận", "Đã xử lý"],
        ["Đơn vị A", "100", "80"],
        ["Đơn vị B", "120", "100"],
    ]

    for row_index, row in enumerate(values):
        for col_index, value in enumerate(row):
            page.insert_text(
                (
                    x[col_index] + 5,
                    y[row_index] + 35,
                ),
                value,
                fontsize=10,
                fontname="Vietnamese",
            )

    doc.save(pdf_path)
    doc.close()

    # Mở lại PDF bằng PyMuPDF thực tế.
    with pymupdf.open(pdf_path) as pdf:
        tables = detect_tables(pdf[0])

        assert len(tables) >= 1

        extracted = tables[0].extract()

        assert len(extracted) >= 3
        all_text = " ".join(
            str(cell)
            for row in extracted
            for cell in row
            if cell
        )

        # Kiểm tra toàn bộ quy trình trích xuất bảng.
        results = extract_tables_from_pdf(
            str(pdf_path)
        )

        assert len(results) >= 1

        table = results[0]

        assert table["document_name"] == "sample_table.pdf"
        assert table["page_number"] == 1
        assert table["table_number"] >= 1

        assert table["headers"]
        assert table["rows"]
        assert table["column_count"] > 0
        assert table["row_count"] > 0

        # Kiểm tra dữ liệu tiếng Việt sau chuẩn hóa.
        extracted_text = " ".join(
            str(value)
            for value in (
                table["headers"]
                + [
                    cell
                    for row in table["rows"]
                    for cell in row
                ]
            )
            if value
        )

        assert "Đơn vị" in extracted_text
        assert "Tiếp nhận" in extracted_text
        assert "Đã xử lý" in extracted_text

def test_pymupdf_supports_find_tables():
    assert hasattr(pymupdf.Page, "find_tables"), (
        "Phiên bản PyMuPDF hiện tại chưa hỗ trợ find_tables()."
    )
