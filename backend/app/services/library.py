"""
무엇: 자료 묶음 하나와 그 자료로 만든 RAG들
하는 일: 문서와 색인을 들고 있다가, 색인이 만들어지면 RAG를 다시 조립한다
근거: docs/decisions/0013-swappable-dataset.md, docs/02-architecture.md "비기능 요구"
이력: 2026-12-24 처음 만듦 / 2026-12-24 색인을 둘(청크, 작은 조각)로 나눔
"""
from collections.abc import Sequence
from pathlib import Path
from threading import Lock

from app.adapters.vector_files import fingerprint, load_vectors, reusable_vectors, save_vectors
from app.assembly import build_rags, infos_for
from app.config import settings
from app.domain.models import Document, Question, Triple
from app.domain.ports import ChatModel, Embedder, Rag, WebSearch
from app.rag.content_check import scan_documents
from app.rag.profile import Profile
from app.retrieval.corpus import Corpus

# 벡터 묶음 이름 → 화면에 보여 줄 이름. 파일 이름은 <이름>_vectors
VECTOR_LABELS = {"chunk": "청크", "child": "작은 조각"}


class ApiKeyMissing(Exception):
    pass


class IndexNotReady(Exception):
    pass


class IndexBusy(Exception):
    pass


class Library:
    def __init__(self, profile: Profile, documents: Sequence[Document], questions: Sequence[Question],
                 triples: Sequence[Triple], index_dir: Path, chat: ChatModel | None, embedder: Embedder | None,
                 web: WebSearch | None = None, skipped: Sequence[tuple[str, list[str]]] = ()):
        """web은 웹 검색을 허용하는 자료에만 준다. eple의 프로젝트 문서처럼 밖으로 나가면 안 되는 자료에는 주지 않는다."""
        self.profile, self.dataset_id, self.name = profile, profile.id, profile.name
        self.skipped = list(skipped)   # 개인정보가 있어 뺀 파일
        self.documents, self.questions = list(documents), list(questions)
        self.findings = scan_documents(documents)
        self._corpus = Corpus.build(documents, triples)
        self.infos = infos_for(self._corpus, profile)
        self._index_dir = index_dir
        self._chat, self._embedder = chat, embedder
        self.web = web
        self._lock = Lock()
        self._rags: dict[str, Rag] = {}
        self._vectors = {}
        for name_ in VECTOR_LABELS:
            found = load_vectors(index_dir, f"{name_}_vectors", self._corpus.pieces(name_), settings.EMBED_MODEL)
            if found is not None:
                self._vectors[name_] = found
        self._reusable = {n: set(reusable_vectors(index_dir, f"{n}_vectors", settings.EMBED_MODEL)) for n in VECTOR_LABELS if n not in self._vectors}
        self._assemble()

    def _missing_texts(self, name: str, have) -> list[str]:
        """새로 임베딩해야 할 글. 같은 글은 한 번만 보낸다."""
        return list(dict.fromkeys(c.text for c in self._corpus.pieces(name) if fingerprint(c.text) not in have))

    def _assemble(self) -> None:
        if self.api_key_ready:
            self._rags = build_rags(self._corpus, self._vectors, self._embedder, self._chat, self.profile)

    @property
    def api_key_ready(self) -> bool:
        return bool(self._chat and self._embedder)

    @property
    def index_building(self) -> bool:
        return self._lock.locked()

    @property
    def vectors(self) -> list[dict]:
        return [{"name": n, "label": label, "count": len(self._corpus.pieces(n)), "ready": n in self._vectors,
                 "to_send": 0 if n in self._vectors else len(self._missing_texts(n, self._reusable[n]))}
                for n, label in VECTOR_LABELS.items()]

    def rag(self, rag_id: str) -> Rag:
        if not self.api_key_ready:
            raise ApiKeyMissing
        if rag_id not in self._rags:
            raise IndexNotReady
        return self._rags[rag_id]

    def build_index(self, names: Sequence[str]) -> list[str]:
        """새로 만든 벡터 묶음의 이름. 이미 있는 것은 OpenAI를 부르지 않는다."""
        if not self.api_key_ready:
            raise ApiKeyMissing
        if not self._lock.acquire(blocking=False):
            raise IndexBusy
        created = []
        try:
            for name in VECTOR_LABELS:
                if name not in names or name in self._vectors:
                    continue
                pieces = self._corpus.pieces(name)
                known = reusable_vectors(self._index_dir, f"{name}_vectors", settings.EMBED_MODEL)
                missing = self._missing_texts(name, known)
                if missing:
                    known |= zip(map(fingerprint, missing), self._embedder.embed_documents(missing))
                vectors = [known[fingerprint(c.text)] for c in pieces]
                save_vectors(self._index_dir, f"{name}_vectors", pieces, settings.EMBED_MODEL, vectors)
                # 하나를 만들 때마다 쓸 수 있게 한다. 다음 것이 실패해도 앞의 것은 남는다
                self._vectors = {**self._vectors, name: vectors}
                self._assemble()
                created.append(name)
            return created
        finally:
            self._lock.release()
