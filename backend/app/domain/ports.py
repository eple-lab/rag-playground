"""
무엇: 안쪽 코드가 바깥에 바라는 약속
하는 일: 답변 모델, 임베딩, RAG가 갖춰야 할 함수를 정한다. 지키기만 하면 바꿔 끼울 수 있다
근거: docs/02-architecture.md "설계 원칙"
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence
from typing import Protocol

from app.domain.models import LlmReply, RagInfo, RagResult, WebReply


class LlmError(Exception):
    """답변 모델이나 임베딩 호출 실패. 원문 메시지에는 내부 정보가 있을 수 있어 담지 않는다."""

    def __init__(self, kind: str, code: str = "llm_failed"):
        super().__init__(kind)
        self.code = code   # 화면에 보여 줄 이유. 문구는 api/routes.py의 MESSAGES에 있다


class ChatModel(Protocol):
    model: str

    def complete(self, system: str, user: str) -> LlmReply: ...


class Embedder(Protocol):
    model: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class WebSearch(Protocol):
    def search(self, query: str) -> WebReply: ...


class Rag(Protocol):
    info: RagInfo

    def run(self, question: str, version: str | None = None, web: WebSearch | None = None) -> RagResult:
        """version은 지시문의 판, web은 웹 검색을 켰을 때만 준다. 필요 없는 RAG는 둘 다 쓰지 않는다."""
        ...
