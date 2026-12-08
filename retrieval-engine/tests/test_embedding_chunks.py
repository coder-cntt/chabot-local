
from pathlib import Path
import numpy as np

from app.pdf_extractor import extract_pdf
from app.text_cleaner import clean_text
from app.chunker import chunk_pages
from app.embedding import embed_passages


PDF_PATH = Path(
    r"D:\offline-rag\data\documents\Public021.pdf"
)


def main():

    print("=" * 60)
    print("OFFLINE RAG - EMBEDDING TEST")
    print("=" * 60)

    # 1. Kiểm tra file PDF
    if not PDF_PATH.exists():
        raise FileNotFoundError(
            f"Không tìm thấy PDF: {PDF_PATH}"
        )

    # 2. Trích xuất nội dung PDF
    print("\n[1/5] Extracting PDF...")

    pages = extract_pdf(str(PDF_PATH))

    print("Total pages:", len(pages))

    # 3. Làm sạch nội dung
    print("\n[2/5] Cleaning text...")

    cleaned_pages = []

    for page in pages:
        cleaned_pages.append({
            "page_number": page["page_number"],
            "text": clean_text(page["text"]),
        })

    # 4. Chia chunks
    print("\n[3/5] Creating chunks...")

    chunks = chunk_pages(cleaned_pages)

    print("Total chunks:", len(chunks))

    if not chunks:
        raise ValueError("PDF không tạo được chunk nào")

    # 5. Tạo embedding
    print("\n[4/5] Generating embeddings...")

    texts = [
        chunk["content"]
        for chunk in chunks
    ]

    vectors = embed_passages(texts)

    # 6. Kiểm tra kết quả
    print("\n[5/5] Validating embeddings...")

    matrix = np.asarray(vectors, dtype=np.float32)

    expected_shape = (len(chunks), 384)

    if matrix.shape != expected_shape:
        raise ValueError(
            f"Sai kích thước embedding: {matrix.shape}, "
            f"mong đợi {expected_shape}"
        )

    if not np.isfinite(matrix).all():
        raise ValueError(
            "Embedding chứa NaN hoặc Infinity"
        )

    norms = np.linalg.norm(matrix, axis=1)

    print("Embedding shape:", matrix.shape)
    print("Vector dimension:", matrix.shape[1])
    print("Total vectors:", matrix.shape[0])
    print("First vector norm:", float(norms[0]))

    print("\n===== SAMPLE RESULT =====")

    for index in range(min(3, len(chunks))):

        print("\nChunk:", index)
        print("Page:", chunks[index]["page_number"])
        print("Content:", chunks[index]["content"][:200])

        print(
            "Vector sample:",
            vectors[index][:10]
        )

    print("\nEMBEDDING TEST: SUCCESS")


if __name__ == "__main__":
    main()
