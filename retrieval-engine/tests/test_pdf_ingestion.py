
from pathlib import Path

from app.pdf_extractor import extract_pdf
from app.text_cleaner import clean_text
from app.chunker import chunk_pages


PDF_PATH = Path(
    r"D:\offline-rag\data\documents\Public021.pdf"
)


def main():

    print("===== PDF EXTRACTION TEST =====")

    pages = extract_pdf(str(PDF_PATH))

    print("Total pages:", len(pages))

    cleaned_pages = []

    for page in pages:

        cleaned = clean_text(page["text"])

        cleaned_pages.append({
            "page_number": page["page_number"],
            "text": cleaned,
        })

        print(
            f"Page {page['page_number']}: "
            f"{len(cleaned)} characters"
        )

    print("\n===== CHUNKING TEST =====")

    chunks = chunk_pages(cleaned_pages)

    print("Total chunks:", len(chunks))

    for chunk in chunks[:5]:

        print("\n-------------------------")
        print("Chunk ID:", chunk["chunk_index"])
        print("Page:", chunk["page_number"])
        print("Tokens:", chunk["token_count"])
        print("Content:")
        print(chunk["content"][:500])

    print("\nPDF EXTRACTION AND CHUNKING: OK")


if __name__ == "__main__":
    main()
