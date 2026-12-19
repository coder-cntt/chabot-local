
from pathlib import Path

# D:\Offline-RAG
BASE_DIR = Path(__file__).resolve().parents[2]

# Model directories
MODEL_DIR = BASE_DIR / "models"
EMBEDDING_MODEL_DIR = (
    MODEL_DIR / "embedding" / "multilingual-e5-small"
)

# Database directories
DATA_DIR = BASE_DIR / "data"
SQLITE_DB_PATH = DATA_DIR / "rag.db"
QDRANT_PATH = DATA_DIR / "qdrant"

# PDF Storage directories
PDF_DIR = DATA_DIR / "documents" / "pdf"
PDF_INBOX_DIR = PDF_DIR / "inbox"
PDF_STORAGE_DIR = PDF_DIR / "library"

# Qdrant collection
QDRANT_COLLECTION = "offline_rag_chunks"

# Embedding configuration
EMBEDDING_DIMENSION = 384
EMBEDDING_DEVICE = "cpu"
EMBEDDING_BATCH_SIZE = 8

# Retrieval configuration
VECTOR_TOP_K = 10
KEYWORD_TOP_K = 10
FINAL_TOP_K = 5

# RRF configuration
RRF_K = 60

# CPU configuration
CPU_THREADS = 4

def ensure_directories():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    QDRANT_PATH.mkdir(parents=True, exist_ok=True)    
    PDF_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    PDF_STORAGE_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# LOCAL LLM CONFIGURATION
# ==========================================

LLM_BASE_URL = "http://127.0.0.1:8080"
LLM_CHAT_ENDPOINT = f"{LLM_BASE_URL}/v1/chat/completions"

LLM_MODEL_NAME = "Qwen3-1.7B"

LLM_TEMPERATURE = 0.2
LLM_TOP_P = 0.8
LLM_MAX_TOKENS = 1600

# Giới hạn context đưa vào LLM.
# Dùng mức vừa phải để phù hợp context window 4096.
RAG_TOP_K = 5
RAG_MAX_CONTEXT_CHARS = 4500
# Ngưỡng cosine thử nghiệm cho relevance gate.
# Cần hiệu chỉnh thêm bằng bộ dữ liệu đánh giá thực tế.
RAG_MIN_COSINE_SCORE = 0.83
LLM_TIMEOUT_SECONDS = 300
