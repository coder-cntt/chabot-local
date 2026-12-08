
import re
import unicodedata


def clean_text(text: str) -> str:
    if not text:
        return ""

    # Chuẩn hóa Unicode tiếng Việt
    text = unicodedata.normalize("NFC", text)

    # Chuẩn hóa ký tự xuống dòng
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Ghép từ bị ngắt dòng bằng dấu gạch nối
    # Ví dụ: chuyển-\nđổi -> chuyểnđổi
    text = re.sub(
        r"(?<=[A-Za-zÀ-ỹ])-\n(?=[a-zà-ỹ])",
        "",
        text,
    )

    # Thay tab bằng khoảng trắng
    text = text.replace("\t", " ")

    # Loại bỏ khoảng trắng ở cuối dòng
    lines = [
        line.strip()
        for line in text.split("\n")
    ]

    # Loại bỏ dòng trống liên tiếp
    cleaned_lines = []

    for line in lines:
        if line:
            cleaned_lines.append(line)
        elif cleaned_lines and cleaned_lines[-1] != "":
            cleaned_lines.append("")

    text = "\n".join(cleaned_lines)

    # Chuẩn hóa khoảng trắng
    text = re.sub(r"[ ]{2,}", " ", text)

    # Giới hạn dòng trống liên tiếp
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
