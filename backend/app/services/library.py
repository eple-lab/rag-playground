"""
무엇: 자료 묶음 하나와 그 자료로 만든 RAG들
하는 일: 문서와 색인을 들고 있다가, 색인이 만들어지면 RAG를 다시 조립한다
근거: docs/decisions/0013-swappable-dataset.md, docs/02-architecture.md "비기능 요구"
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence
from pathlib import Path
from threading import Lock

from app.adapters.vector_files import load_vectors, save_vectors
from app.assembly import build_rags
from app.config import settings
from app.domain.models import Document, Question, Triple
from app.domain.ports import ChatModel, Embedder, Rag
from app.retrieval.chunks import split_documents
from app.services.content_scan import scan_documents


class ApiKeyMissing(Exception):
    pass


class IndexNotReady(Exception):
    pass


class IndexBusy(Exception):
    pass


class Library:
    def __init__(self, dataset_id: str, name: str, documents: Sequence[Document], questions: Sequence[Question],
                 triples: Sequence[Triple], index_dir: Path, chat: ChatModel | None, embedder: Embedder | None):
        self.dataset_id, self.name = dataset_id, name
        self.documents, self.questions = list(documents), list(questions)
        self.findings = scan_documents(documents)
        self._triples, self._index_dir = triples, index_dir
        self._chat, self._embedder = chat, embedder
        self._chunks = split_documents(documents)
        self._lock = Lock()
        self._rags: dict[str, Rag] = {}
        self._assemble(load_vectors(index_dir, "chunk_vectors", self._chunks, settings.EMBED_MODEL))

    def _assemble(self, vectors) -> None:
        self.index_ready = vectors is not None
        if self._chat and self._embedder:
            self._rags = build_rags(self._chunks, self._triples, vectors, self._embedder, self._chat)

    @property
    def api_key_ready(self) -> bool:
        return bool(self._chat and self._embedder)

    @property
    def index_building(self) -> bool:
        return self._lock.locked()

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    def rag(self, rag_id: str) -> Rag:
        if not self.api_key_ready:
            raise ApiKeyMissing
        if rag_id not in self._rags:
            raise IndexNotReady
        return self._rags[rag_id]

    def build_index(self) -> bool:
        """새로 만들었으면 True. 이미 있으면 OpenAI를 부르지 않는다."""
        if not self.api_key_ready:
            raise ApiKeyMissing
        if not self._lock.acquire(blocking=False):
            raise IndexBusy
        try:
            if self.index_ready:
                return False
            vectors = self._embedder.embed_documents([c.text for c in self._chunks])
            save_vectors(self._index_dir, "chunk_vectors", self._chunks, settings.EMBED_MODEL, vectors)
            self._assemble(vectors)
            return True
        finally:
            self._lock.release()
