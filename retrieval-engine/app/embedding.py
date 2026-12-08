
import os

# Bảo đảm không tự tải model từ Internet khi chạy.
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"

from functools import lru_cache

import torch
from sentence_transformers import SentenceTransformer

from app.config import (
    EMBEDDING_MODEL_DIR,
    EMBEDDING_DEVICE,
    EMBEDDING_BATCH_SIZE,
    CPU_THREADS,
)


@lru_cache(maxsize=1)
def get_embedding_model():
    if not EMBEDDING_MODEL_DIR.exists():
        raise FileNotFoundError(
            f"Không tìm thấy Embedding Model: {EMBEDDING_MODEL_DIR}"
        )

    torch.set_num_threads(CPU_THREADS)

    model = SentenceTransformer(
        str(EMBEDDING_MODEL_DIR),
        device=EMBEDDING_DEVICE,
        local_files_only=True,
    )

    model.max_seq_length = 512

    return model


def embed_passages(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    model = get_embedding_model()

    prepared_texts = [
        f"passage: {text.strip()}"
        for text in texts
    ]

    vectors = model.encode(
        prepared_texts,
        batch_size=EMBEDDING_BATCH_SIZE,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    return vectors.tolist()


def embed_query(query: str) -> list[float]:
    if not query or not query.strip():
        raise ValueError("Câu truy vấn không được để trống")

    model = get_embedding_model()

    prepared_query = f"query: {query.strip()}"

    vector = model.encode(
        [prepared_query],
        batch_size=1,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )[0]

    return vector.tolist()
