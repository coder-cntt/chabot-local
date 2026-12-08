
from sentence_transformers import SentenceTransformer
from pathlib import Path

MODEL_NAME = "intfloat/multilingual-e5-small"

BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BASE_DIR / "models" / "embedding" / "multilingual-e5-small"

print("Dang tai mo hinh:", MODEL_NAME)

model = SentenceTransformer(
    MODEL_NAME,
    device="cpu"
)

model.save(str(MODEL_DIR))

print("Tai mo hinh thanh cong!")
print("Vi tri:", MODEL_DIR)
print("So chieu vector:", model.get_sentence_embedding_dimension())
