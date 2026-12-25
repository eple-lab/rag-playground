"""
무엇: HyDE RAG
하는 일: 답변처럼 보이는 글을 먼저 지어내고, 질문 대신 그 글과 가까운 청크를 찾는다
근거: docs/10-rag-methods.md 4번. HyDE(arXiv 2212.10496). 논문은 글을 여러 개 써서 평균을 내지만
      여기서는 1개만 쓴다. 원래 질문을 섞지 않는 것은 논문의 기본 식과 같다
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Mapping, Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.retrieval.vector import VectorSearch

MAX_CHARS = 1000

PROMPT = """질문에 답하는 한국어 위키백과 문단을 하나 써라.
- 3~5문장으로, 위키백과처럼 사실을 설명하는 말투로 써라.
- 검색에만 쓰는 글이다. 확실하지 않아도 그럴듯하게 쓰고, 모른다고 쓰지 마라.
- 문단만 써라."""


class HydeRag(ChunkRag):
    info = RagInfo(id="hyde", name="HyDE", group="검색 품질", summary="가짜 답변을 먼저 쓰고, 그 글과 가까운 청크를 찾아요.",
                   min_llm_calls=2, max_llm_calls=2, needs_vectors=("chunk",))

    def __init__(self, chunks: Sequence[Chunk], vector: VectorSearch, chat: ChatModel):
        super().__init__(chunks, chat)
        self._vector = vector

    def find(self, question: str, chat: ChatModel, prompts: Mapping[str, str]) -> tuple[list[ChunkEvidence], list[Step]]:
        passage = chat.complete(PROMPT, question).text.strip()[:MAX_CHARS]
        # 질문의 순위는 무엇이 달라졌는지 보여 주는 데만 쓴다
        (ranking, sims), (by_question, _) = self._vector.rankings([passage, question])
        before = {i: r for r, i in enumerate(by_question, start=1)}
        evidence = [self._evidence(i, rank, f"유사도 {sims[i]:.2f} · 질문으로는 {before[i]}위", question_rank=before[i])
                    for rank, i in enumerate(ranking[:settings.TOP_K], start=1)]
        new = sum(e.extra["question_rank"] > settings.TOP_K for e in evidence)
        return evidence, [
            Step("hypothetical", "검색용 글 짓기 (사실이 아님)", passage),
            Step("vector_search", "지어낸 글로 찾기", f"질문으로는 {settings.TOP_K}위 안에 없던 청크 {new}개가 들어왔어요. 지어낸 글은 답변의 근거로 쓰지 않아요")]
