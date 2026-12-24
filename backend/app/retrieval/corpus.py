"""
무엇: 자료 하나를 RAG가 쓰는 모양으로 나눠 둔 묶음
하는 일: 문서를 청크와 작은 조각으로 자르고, 조각이 어느 청크에서 왔는지 기억한다
근거: docs/05-data-model.md
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.models import Chunk, Document, Triple
from app.retrieval.chunks import split_children, split_documents


@dataclass(frozen=True)
class Corpus:
    documents: list[Document]
    triples: list[Triple]
    chunks: list[Chunk]
    children: list[Chunk]
    parent_of: list[int]

    @classmethod
    def build(cls, documents: Sequence[Document], triples: Sequence[Triple]) -> "Corpus":
        chunks = split_documents(documents)
        children, parent_of = split_children(chunks)
        return cls(list(documents), list(triples), chunks, children, parent_of)

    def pieces(self, vectors: str) -> list[Chunk]:
        """벡터 묶음 이름에 맞는 글."""
        return {"chunk": self.chunks, "child": self.children}[vectors]
