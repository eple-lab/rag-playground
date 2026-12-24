"""
무엇: Naive RAG
하는 일: 질문과 뜻이 가까운 청크 6개를 찾아 답한다. 다른 방식의 비교 기준이다
근거: docs/10-rag-methods.md 1번, 노트북 셀 45·128
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.retrieval.vector import VectorSearch


class NaiveRag(ChunkRag):
    info = RagInfo(id="naive", name="Naive", group="기준", summary="질문과 뜻이 가까운 청크를 찾아 답해요. 다른 방식의 비교 기준이에요.",
                   min_llm_calls=1, max_llm_calls=1, needs_vectors=True)

    def __init__(self, chunks: Sequence[Chunk], vector: VectorSearch, chat: ChatModel):
        super().__init__(chat)
        self._chunks, self._vector = chunks, vector

    def find(self, question: str) -> tuple[list[ChunkEvidence], list[Step]]:
        ranking, sims = self._vector.ranking(question)
        evidence = [ChunkEvidence(self._chunks[i].title, self._chunks[i].text, rank, f"유사도 {sims[i]:.2f}",
                                  {"similarity": round(float(sims[i]), 4)})
                    for rank, i in enumerate(ranking[:settings.TOP_K], start=1)]
        return evidence, [Step("vector_search", "뜻으로 찾기", f"청크 {len(ranking)}개 중 {len(evidence)}개")]
