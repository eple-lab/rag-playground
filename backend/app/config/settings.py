"""
무엇: 설정값과 파일 위치
하는 일: 모델 이름, 청크 크기, 데이터 폴더를 한곳에 모은다
근거: docs/03-rag-survey.md "공통 설정", docs/05-data-model.md
이력: 2026-12-24 처음 만듦
"""
import os
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.environ.get("RAG_DATA_DIR", REPO_DIR / "data"))

CHAT_MODEL = "gpt-5.6-luna"
EMBED_MODEL = "text-embedding-3-small"
LLM_TIMEOUT_SECONDS = 120
LLM_MAX_RETRIES = 3

HOST = "127.0.0.1"   # 다른 기기에서 접속하지 못하게 한다. 바꾸지 않는다
PORT = 8000
# 개발용 화면(Vite)의 주소
ALLOWED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
MAX_QUESTION_CHARS = 500
LOG_PAGE_SIZE = 20

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120
CHILD_SIZE = 200
CHILD_OVERLAP = 40
TOP_K = 6
CHUNK_CHARS_IN_PROMPT = 700
MAX_CONTEXT_CHARS = 12_000

# 자료마다 삼중항 파일이 다르다 (D-0013)
TRIPLE_FILES = {"movies": "triples_gpt-5.6-luna.json"}


def source_dir(dataset_id: str) -> Path:
    return DATA_DIR / "source" / dataset_id


def index_dir(dataset_id: str) -> Path:
    return DATA_DIR / "index" / dataset_id


def log_db_path() -> Path:
    return DATA_DIR / "logs" / "playground.db"


def triples_path(dataset_id: str) -> Path:
    return DATA_DIR / "raw" / TRIPLE_FILES[dataset_id]
