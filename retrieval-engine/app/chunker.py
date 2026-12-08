
from functools import lru_cache

from transformers import AutoTokenizer

from app.config import EMBEDDING_MODEL_DIR


CHUNK_SIZE = 400
CHUNK_OVERLAP = 60


@lru_cache(maxsize=1)
def get_tokenizer():
    return AutoTokenizer.from_pretrained(
        str(EMBEDDING_MODEL_DIR),
        local_files_only=True,
        use_fast=True,
    )


def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[dict]:

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size phải lớn hơn 0")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap phải >= 0 và nhỏ hơn chunk_size"
        )

    tokenizer = get_tokenizer()

    # Lấy vị trí bắt đầu và kết thúc của từng token
    encoded = tokenizer(
        text,
        add_special_tokens=False,
        return_offsets_mapping=True,
        truncation=False,
    )

    offsets = encoded["offset_mapping"]

    if not offsets:
        return []

    chunks = []

    start_token = 0
    chunk_index = 0

    while start_token < len(offsets):

        end_token = min(
            start_token + chunk_size,
            len(offsets),
        )

        char_start = offsets[start_token][0]
        char_end = offsets[end_token - 1][1]

        chunk_content = text[
            char_start:char_end
        ].strip()

        if chunk_content:
            chunks.append({
                "chunk_index": chunk_index,
                "content": chunk_content,
                "token_count": end_token - start_token,
            })

            chunk_index += 1

        if end_token >= len(offsets):
            break

        start_token = end_token - overlap

    return chunks


def chunk_pages(pages: list[dict]) -> list[dict]:
    """
    Chia từng trang PDF thành các chunk riêng biệt.
    Giữ lại page_number.
    """

    all_chunks = []

    global_chunk_index = 0

    for page in pages:

        page_number = page["page_number"]

        chunks = chunk_text(page["text"])

        for chunk in chunks:
            all_chunks.append({
                "chunk_index": global_chunk_index,
                "page_number": page_number,
                "content": chunk["content"],
                "token_count": chunk["token_count"],
            })

            global_chunk_index += 1

    return all_chunks
