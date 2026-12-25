"""
무엇: 쿼리 확장 RAG (Multi-Query)
하는 일: 역할이 다른 검색어 3개(다른 낱말, 먼저 알아야 할 사실, 핵심어)를 만들어 원래 질문과 함께 찾고, 네 순위를 합친다
근거: docs/10-rag-methods.md 3번. RAG-Fusion(arXiv 2402.03367)의 질문 만들기 + RRF.
      논문은 질문 수와 원래 질문 포함 여부를 정해 두지 않아, 3개 + 원래 질문으로 정했다
이력: 2026-12-24 처음 만듦 / 2026-12-25 표현만 바꾸던 지시문을 역할을 나누는 것으로 바꿈(평가 기록)
"""
import re
from collections.abc import Mapping, Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.rag.prompt_versions import MULTI_QUERY
from app.retrieval.fusion import rrf
from app.retrieval.vector import VectorSearch

COUNT = 3
MAX_CHARS = 200

_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])?\s*")


def parse_queries(text: str, question: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        q = _BULLET.sub("", line).strip().strip("\"'").strip()
        if 1 < len(q) <= MAX_CHARS and q != question and q not in out:
            out.append(q)
    return out[:COUNT]


class MultiQueryRag(ChunkRag):
    info = RagInfo(id="multi_query", name="쿼리 확장", group="검색 품질", summary="질문을 여러 표현으로 바꿔 함께 찾아요.",
                   min_llm_calls=2, max_llm_calls=2, needs_vectors=("chunk",),
                   prompt_versions=MULTI_QUERY, default_version="v2")

    def __init__(self, chunks: Sequence[Chunk], vector: VectorSearch, chat: ChatModel):
        super().__init__(chunks, chat)
        self._vector = vector

    def find(self, question: str, chat: ChatModel, prompts: Mapping[str, str]) -> tuple[list[ChunkEvidence], list[Step]]:
        queries = parse_queries(chat.complete(prompts["rewrite"], question).text, question)
        k = settings.TOP_K
        rankings = [r for r, _ in self._vector.rankings([question, *queries])]
        top = rrf(rankings)[:k]
        names = ["원래 질문", *(f"바꾼 질문 {n}" for n in range(1, len(queries) + 1))]
        evidence = []
        for rank, i in enumerate(top, start=1):
            found_by = [name for name, r in zip(names, rankings) if i in r[:k]]
            evidence.append(self._evidence(i, rank, "찾은 질문: " + ", ".join(found_by) if found_by else "여러 질문에서 고르게 가까움",
                                           ranks=[r.index(i) + 1 for r in rankings]))
        new = sum(i not in rankings[0][:k] for i in top)
        rewritten = "\n".join(f"{n}. {q}" for n, q in enumerate(queries, start=1))
        return evidence, [
            Step("rewrite", "질문 바꾸기", rewritten or "쓸 만한 질문을 만들지 못해 원래 질문만 썼어요"),
            Step("vector_search", f"질문 {len(rankings)}개로 찾기", f"원래 질문만으로는 {k}위 안에 없던 청크 {new}개가 들어왔어요"),
            Step("fusion", "순위 합치기", f"{len(rankings)}개 순위를 합쳐 {len(evidence)}개")]
