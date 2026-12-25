"""
무엇: 리랭킹 RAG
하는 일: 벡터 검색으로 20개를 넉넉히 찾고, LLM이 다시 매긴 순서로 6개를 고른다
근거: docs/10-rag-methods.md 7번, docs/decisions/0011-llm-reranker.md.
      번호를 붙이고 "[2] > [3] > [1]"처럼 순서만 받는 방법은 RankGPT(arXiv 2304.09542)를 따랐다
이력: 2026-12-24 처음 만듦
"""
import re
from collections.abc import Mapping, Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.rag.prompts import SAFETY_RULES, tidy, wrap_external
from app.retrieval.vector import VectorSearch

CANDIDATES = 20

PROMPT = f"""너는 검색 결과의 순서를 다시 매긴다. 번호가 붙은 글을 질문에 답하는 데 도움이 되는 순서로 놓아라.
- 질문의 답이나 답에 닿는 데 필요한 사실이 적힌 글이 먼저다.
- 모든 번호를 한 번씩 써서 [2] > [3] > [1] 모양으로만 답하라. 설명하지 마라.

{SAFETY_RULES}"""


def parse_order(text: str, count: int) -> tuple[list[int], int]:
    """(0부터 센 순서, 원래 순위로 채운 수). 없는 번호와 겹친 번호는 버린다."""
    order = list(dict.fromkeys(n - 1 for n in map(int, re.findall(r"\[(\d{1,3})\]", text)) if 1 <= n <= count))
    rest = [i for i in range(count) if i not in order]
    return order + rest, len(rest)


class RerankRag(ChunkRag):
    info = RagInfo(id="rerank", name="리랭킹", group="검색 품질", summary="20개를 찾은 뒤 다시 순서를 매겨 6개를 골라요.",
                   min_llm_calls=2, max_llm_calls=2, needs_vectors=("chunk",))

    def __init__(self, chunks: Sequence[Chunk], vector: VectorSearch, chat: ChatModel):
        super().__init__(chunks, chat)
        self._vector = vector

    def find(self, question: str, chat: ChatModel, prompts: Mapping[str, str]) -> tuple[list[ChunkEvidence], list[Step]]:
        ranking, _ = self._vector.ranking(question)
        candidates = ranking[:CANDIDATES]
        # 답변 단계가 읽을 만큼만 보여 준다. 읽지 못할 뒷부분을 보고 고르지 않게 한다
        listing = "\n\n".join(
            f"[{n}] ({self._chunks[i].title}) {tidy(self._chunks[i].text, self.chars_in_prompt)}"
            for n, i in enumerate(candidates, start=1))
        reply = chat.complete(PROMPT, f"{wrap_external(listing)}\n\n질문: {question}\n순서:").text
        order, filled = parse_order(reply, len(candidates))
        top = order[:settings.TOP_K]
        evidence = [self._evidence(candidates[old], rank, f"{old + 1}위 → {rank}위", first_rank=old + 1)
                    for rank, old in enumerate(top, start=1)]
        raised = sum(old >= settings.TOP_K for old in top)
        detail = f"처음에 {settings.TOP_K}위 밖이던 청크 {raised}개가 올라왔어요"
        if filled:
            detail += f". LLM이 빠뜨린 번호 {filled}개는 원래 순위로 채웠어요"
        return evidence, [Step("vector_search", "넉넉히 찾기", f"청크 {len(ranking)}개 중 {len(candidates)}개"),
                          Step("rerank", "다시 순서 매기기", detail)]
