from pathlib import Path
import pymupdf


def extract_pdf(pdf_path: str) -> list[dict]:
    """
    Trích xuất văn bản PDF theo từng trang bằng PyMuPDF.

    Không sử dụng OCR.

    Output:
    [
        {
            "page_number": 1,
            "text": "Nội dung trang 1...",
            "has_text": True
        },
        {
            "page_number": 2,
            "text": "",
            "has_text": False
        }
    ]
    """

    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file PDF: {path}"
        )

    if path.suffix.lower() != ".pdf":
        raise ValueError(
            "File đầu vào phải có định dạng PDF"
        )

    pages = []

    with pymupdf.open(str(path)) as document:

        if document.is_encrypted:
            raise ValueError(
                "PDF đang được mã hóa hoặc yêu cầu mật khẩu."
            )

        for page_index, page in enumerate(document):

            text = page.get_text("text") or ""
            has_text = bool(text.strip())

            pages.append({
                "page_number": page_index + 1,
                "text": text,
                "has_text": has_text,
            })

    if not pages:
        raise ValueError(
            "PDF không có trang nào để xử lý."
        )

    return pages
