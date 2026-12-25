"""
무엇: 부모 문서 검색 RAG (Parent-Child, Small-to-Big)
하는 일: 200자 조각으로 정확히 찾고, 그 조각이 든 800자 청크를 통째로 넘긴다
근거: docs/10-rag-methods.md 6번
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Mapping, Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.retrieval.vector import VectorSearch


class ParentChildRag(ChunkRag):
    info = RagInfo(id="parent_child", name="부모 문서", group="검색 품질", summary="작은 조각으로 찾고, 그 조각이 든 큰 청크를 넘겨요.",
                   min_llm_calls=1, max_llm_calls=1, needs_vectors=("child",))
    # 맞은 조각이 청크 끝에 있어도 잘리지 않게 통째로 넘긴다
    chars_in_prompt = settings.CHUNK_SIZE

    def __init__(self, chunks: Sequence[Chunk], children: Sequence[Chunk], parent_of: Sequence[int],
                 child_vector: VectorSearch, chat: ChatModel):
        super().__init__(chunks, chat)
        self._children, self._parent_of, self._vector = children, parent_of, child_vector

    def find(self, question: str, chat: ChatModel, prompts: Mapping[str, str]) -> tuple[list[ChunkEvidence], list[Step]]:
        ranking, sims = self._vector.ranking(question)
        best: dict[int, int] = {}   # 부모 번호 → 가장 잘 맞은 조각 번호
        used = 0
        for child in ranking:
            if len(best) == settings.TOP_K:
                break
            used += 1
            best.setdefault(self._parent_of[child], child)
        evidence = [self._evidence(parent, rank, f"조각 유사도 {sims[child]:.2f}", self._children[child].text)
                    for rank, (parent, child) in enumerate(best.items(), start=1)]
        return evidence, [
            Step("child_search", "작은 조각으로 찾기", f"200자 조각 {len(self._children):,}개 중 위에서 {used}개를 봤어요"),
            Step("to_parent", "큰 청크로 넓히기", f"같은 청크의 조각을 묶어 {len(evidence)}개")]
