
import argparse
from pathlib import Path

import fitz
from paddleocr import PPStructureV3


def create_pipeline():
    print("Initializing PP-StructureV3 on CPU...")
    print("oneDNN acceleration: DISABLED")

    return PPStructureV3(
        lang="vi",
        device="cpu",
        cpu_threads=2,

        # Khắc phục lỗi PIR / oneDNN
        enable_mkldnn=False,

        use_table_recognition=True,
        use_formula_recognition=False,
        use_chart_recognition=False,
        use_seal_recognition=False,

        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,

        format_block_content=True,
    )


def render_pdf_page(pdf_path, page_number, output_path):
    with fitz.open(pdf_path) as document:
        if page_number < 1 or page_number > len(document):
            raise ValueError(
                f"PDF chỉ có {len(document)} trang."
            )

        page = document[page_number - 1]

        # Render ở độ phân giải vừa phải để giảm RAM.
        pix = page.get_pixmap(
            matrix=fitz.Matrix(1.5, 1.5),
            alpha=False
        )

        pix.save(str(output_path))

        print("PDF pages:", len(document))
        print("Selected page:", page_number)
        print("Original text characters:", len(page.get_text("text")))


def run_test(pdf_path, page_number):
    pdf_path = Path(pdf_path).resolve()

    if not pdf_path.exists():
        raise FileNotFoundError(pdf_path)

    base_dir = Path(__file__).resolve().parents[2]

    temp_dir = base_dir / "ocr-engine" / "tmp"
    output_dir = (
        base_dir
        / "ocr-engine"
        / "output"
        / pdf_path.stem
        / f"page_{page_number:04d}"
    )

    temp_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    image_path = temp_dir / "ocr_test_page.png"

    render_pdf_page(
        pdf_path,
        page_number,
        image_path
    )

    pipeline = create_pipeline()

    print("\nRunning document parsing...")

    results = pipeline.predict(
        input=str(image_path)
    )

    result_count = 0

    for index, result in enumerate(results, start=1):
        result_count += 1

        result.save_to_json(
            save_path=str(output_dir)
        )

        result.save_to_markdown(
            save_path=str(output_dir)
        )

        print(f"Processed result: {index}")

    print("\n===== OUTPUT FILES =====")

    for file_path in output_dir.rglob("*"):
        if file_path.is_file():
            print(file_path)

    print("\nTotal results:", result_count)
    print("Output directory:", output_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "pdf",
        help="Path to input PDF"
    )

    parser.add_argument(
        "--page",
        type=int,
        default=1,
        help="Page number (starting at 1)"
    )

    args = parser.parse_args()

    run_test(
        pdf_path=args.pdf,
        page_number=args.page
    )
