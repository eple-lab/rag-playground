"""
무엇: 하이브리드 검색 RAG
하는 일: 단어 검색과 뜻 검색의 순위를 합쳐 청크 6개를 찾아 답한다
근거: docs/10-rag-methods.md 2번, 노트북 셀 48·128
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.retrieval.bm25 import Bm25Search
from app.retrieval.fusion import rrf
from app.retrieval.vector import VectorSearch


class HybridRag(ChunkRag):
    info = RagInfo(id="hybrid", name="하이브리드", group="검색 품질", summary="단어 검색과 뜻 검색의 순위를 합쳐요.",
                   min_llm_calls=1, max_llm_calls=1, needs_vectors=True)

    def __init__(self, chunks: Sequence[Chunk], bm25: Bm25Search, vector: VectorSearch, chat: ChatModel):
        super().__init__(chat)
        self.bm25 = bm25
        self._chunks, self._vector = chunks, vector

    def find(self, question: str) -> tuple[list[ChunkEvidence], list[Step]]:
        by_word = self.bm25.ranking(question)
        by_meaning, _ = self._vector.ranking(question)
        word_rank = {i: r for r, i in enumerate(by_word, start=1)}
        meaning_rank = {i: r for r, i in enumerate(by_meaning, start=1)}
        top = rrf([by_word, by_meaning])[:settings.TOP_K]
        evidence = [ChunkEvidence(self._chunks[i].title, self._chunks[i].text, rank,
                                  f"단어 {word_rank[i]}위 · 뜻 {meaning_rank[i]}위",
                                  {"bm25_rank": word_rank[i], "vector_rank": meaning_rank[i]})
                    for rank, i in enumerate(top, start=1)]
        return evidence, [Step("bm25_search", "단어로 찾기", f"1위 {self._chunks[by_word[0]].title}"),
                          Step("vector_search", "뜻으로 찾기", f"1위 {self._chunks[by_meaning[0]].title}"),
                          Step("fusion", "순위 합치기", f"두 순위를 합쳐 {len(evidence)}개")]
