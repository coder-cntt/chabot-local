
from pathlib import Path
import fitz


def extract_pdf(pdf_path: str) -> list[dict]:
    """
    Trích xuất văn bản PDF theo từng trang.

    Output:
    [
        {
            "page_number": 1,
            "text": "Nội dung trang 1..."
        }
    ]
    """

    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file PDF: {path}"
        )

    if path.suffix.lower() != ".pdf":
        raise ValueError("File đầu vào phải có định dạng PDF")

    pages = []

    with fitz.open(str(path)) as document:

        if document.is_encrypted:
            raise ValueError(
                "PDF đang được mã hóa hoặc yêu cầu mật khẩu."
            )

        for page_index, page in enumerate(document):

            text = page.get_text("text")

            if text and text.strip():
                pages.append({
                    "page_number": page_index + 1,
                    "text": text,
                })

    if not pages:
        raise ValueError(
            "Không trích xuất được văn bản. "
            "PDF có thể là tài liệu scan dạng ảnh."
        )

    return pages
